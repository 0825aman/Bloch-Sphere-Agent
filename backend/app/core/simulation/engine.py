"""
Qiskit simulation engine — Phase 3.

Wraps Qiskit + Qiskit Aer to perform accurate quantum gate simulation.
All numerical quantum calculations happen here; the LLM never touches this.

Phase 1 scope: single-qubit gate simulation with Bloch vector output.
Phase 3 adds:
  - _circuit_to_qiskit(): translate the Circuit Pydantic model → Qiskit QuantumCircuit
  - simulate_circuit(): full statevector simulation → SimulationResult
  - simulate_circuit_steps(): step-by-step snapshots → List[SimulationResult]
  - measure_circuit(): sampled measurement → MeasurementResult
"""

from __future__ import annotations

import math
import time
import uuid
from datetime import datetime, timezone
from typing import List, Optional

import numpy as np
from qiskit import QuantumCircuit
from qiskit_aer import AerSimulator
from qiskit.quantum_info import Statevector

from app.core.simulation.bloch import (
    _serialize_density_matrix,
    bloch_from_statevector,
    partial_trace_qubit,
    qubit_bloch_from_statevector,
    bloch_from_density_matrix,
    reduced_qubit_state,
)
from app.core.simulation.results import (
    BasisStateAmplitude,
    BlochVector,
    EntanglementInfo,
    MeasurementResult,
    MultiQubitSimRequest,
    MultiQubitSimResponse,
    ReducedQubitState,
    SimulationResult,
    SingleQubitSimRequest,
    SingleQubitSimResponse,
)
from app.core.circuit.models import Circuit, Gate, GateType, Qubit, InitialState
from app.core.observability.metrics import metrics
from app.core.simulation.limits import (
    run_bounded_simulation,
    validate_simulation_resources,
)


# ── Gate catalog: maps GateType string → Qiskit circuit builder ─────────────
#
# Each entry is a function that appends the gate to a 1-qubit QuantumCircuit.
# This catalog exactly mirrors the GATES object in index 1.html.

def _build_single_qubit_circuit(gate_type: str, params: dict) -> QuantumCircuit:
    """Build a 1-qubit Qiskit QuantumCircuit for the requested gate."""
    qc = QuantumCircuit(1)
    theta = params.get("theta", math.pi / 2)

    match gate_type:
        case "X":    qc.x(0)
        case "Y":    qc.y(0)
        case "Z":    qc.z(0)
        case "H":    qc.h(0)
        case "S":    qc.s(0)
        case "Sdg":  qc.sdg(0)
        case "T":    qc.t(0)
        case "Tdg":  qc.tdg(0)
        case "SX":   qc.sx(0)
        case "SXdg": qc.sxdg(0)
        case "RX":   qc.rx(theta, 0)
        case "RY":   qc.ry(theta, 0)
        case "RZ":   qc.rz(theta, 0)
        case _:
            raise ValueError(f"Unknown single-qubit gate type: {gate_type!r}")

    return qc


def _bloch_to_statevector(bv: BlochVector) -> np.ndarray:
    """
    Reconstruct a 2-element complex statevector from a Bloch vector.
    This works only for PURE states (|r| = 1).
    Uses the standard spherical parametrisation:
      |ψ⟩ = cos(θ/2)|0⟩ + e^{iφ} sin(θ/2)|1⟩
    """
    theta = math.acos(max(-1.0, min(1.0, bv.z)))          # polar angle
    phi   = math.atan2(bv.y, bv.x) if (abs(bv.x) > 1e-9 or abs(bv.y) > 1e-9) else 0.0
    alpha = math.cos(theta / 2.0)
    beta  = complex(math.cos(phi), math.sin(phi)) * math.sin(theta / 2.0)
    return np.array([alpha, beta], dtype=complex)


def simulate_single_qubit(request: SingleQubitSimRequest) -> SingleQubitSimResponse:
    """
    Apply a single gate to a qubit state and return the resulting Bloch state.

    The initial state is provided as a Bloch vector in the request.
    If not provided, |0⟩ is assumed.
    The gate is applied using Qiskit Aer statevector simulation.
    The resulting statevector is converted to a Bloch vector via density matrix analysis.
    """
    # Determine initial statevector
    if request.initial_bloch_vector is not None:
        # Reconstruct statevector from Bloch vector (pure state only in Phase 1)
        init_sv = _bloch_to_statevector(request.initial_bloch_vector)
    else:
        init_sv = np.array([1.0, 0.0], dtype=complex)   # |0⟩

    # Build Qiskit circuit
    gate_circuit = _build_single_qubit_circuit(
        request.gate_type,
        request.parameters,
    )

    # Evolve the initial state through the circuit using Statevector
    initial_state = Statevector(init_sv)
    final_state = initial_state.evolve(gate_circuit)
    sv_array = np.array(final_state.data, dtype=complex)

    # Compute Bloch vector from the resulting statevector
    bv = bloch_from_statevector(sv_array)

    # Assemble the reduced qubit state (includes angles, label, purity)
    rqs = reduced_qubit_state("q0", bv)

    return SingleQubitSimResponse(
        bloch_vector=bv,
        theta_deg=rqs.theta_deg,
        phi_deg=rqs.phi_deg,
        state_label=rqs.state_label,
        purity=rqs.purity,
        is_mixed=rqs.is_mixed,
    )


# ── Phase 3: Multi-qubit circuit simulation ───────────────────────────────────

# Initial state vectors for each InitialState enum value.
_INITIAL_SV: dict[InitialState, np.ndarray] = {
    InitialState.ZERO:  np.array([1.0, 0.0], dtype=complex),
    InitialState.ONE:   np.array([0.0, 1.0], dtype=complex),
    InitialState.PLUS:  np.array([1.0,  1.0], dtype=complex) / math.sqrt(2),
    InitialState.MINUS: np.array([1.0, -1.0], dtype=complex) / math.sqrt(2),
}


def _initial_statevector(circuit: Circuit) -> np.ndarray:
    """
    Build the global initial statevector for the full circuit from per-qubit
    initial states using the tensor product.

    Qiskit convention (little-endian):  qubit 0 is the rightmost / LSB qubit.
    The tensor product order is q[n-1] ⊗ ... ⊗ q[1] ⊗ q[0].
    We build it left-to-right across qubits, which produces this ordering.
    """
    qubits_sorted = sorted(circuit.qubits, key=lambda q: q.index)
    # Start from qubit 0's initial state and tensor-product rightward
    sv = _INITIAL_SV[qubits_sorted[0].initial_state]
    for qubit in qubits_sorted[1:]:
        sv = np.kron(_INITIAL_SV[qubit.initial_state], sv)
    return sv


def _circuit_to_qiskit(circuit: Circuit, up_to_step: Optional[int] = None) -> QuantumCircuit:
    """
    Translate a Circuit Pydantic model into a Qiskit QuantumCircuit.

    Gate ordering: gates are applied in ascending `step` order.
    Within the same step, gates on different qubits commute, so order is arbitrary.

    up_to_step: if given, include only gates with gate.step <= up_to_step.
                This is used by simulate_circuit_steps().

    Gate mapping (GateType → Qiskit method):
        Single-qubit: H, X, Y, Z, S, Sdg, T, Tdg, SX, SXdg, RX, RY, RZ, I
        Two-qubit:    CNOT (cx), CZ (cz), SWAP (swap)
        Three-qubit:  CCX (ccx / Toffoli)
        Special:      Measure, Barrier  — skipped for statevector simulation
    """
    n = circuit.num_qubits
    qc = QuantumCircuit(n)

    # Build a qubit_id → index mapping
    qubit_index: dict[str, int] = {q.id: q.index for q in circuit.qubits}

    # Sort gates by step, then by gate id for determinism within a step
    gates_sorted = sorted(circuit.gates, key=lambda g: (g.step, g.id))

    for gate in gates_sorted:
        if up_to_step is not None and gate.step > up_to_step:
            break

        # Skip non-unitary operations (Measure, Barrier) for statevector sim
        if gate.type in (GateType.MEASURE, GateType.BARRIER):
            continue

        # Resolve qubit indices
        try:
            target_idxs = [qubit_index[t] for t in gate.targets]
            control_idxs = [qubit_index[c] for c in gate.controls]
        except KeyError as exc:
            raise ValueError(f"Gate {gate.id} references unknown qubit: {exc}") from exc

        p = gate.parameters
        theta = p.theta if p.theta is not None else math.pi / 2

        match gate.type:
            # ── Single-qubit gates ──────────────────────────────────────────
            case GateType.H:
                qc.h(target_idxs[0])
            case GateType.X:
                qc.x(target_idxs[0])
            case GateType.Y:
                qc.y(target_idxs[0])
            case GateType.Z:
                qc.z(target_idxs[0])
            case GateType.S:
                qc.s(target_idxs[0])
            case GateType.SDG:
                qc.sdg(target_idxs[0])
            case GateType.T:
                qc.t(target_idxs[0])
            case GateType.TDG:
                qc.tdg(target_idxs[0])
            case GateType.SX:
                qc.sx(target_idxs[0])
            case GateType.SXDG:
                qc.sxdg(target_idxs[0])
            case GateType.I:
                qc.id(target_idxs[0])
            case GateType.RX:
                qc.rx(theta, target_idxs[0])
            case GateType.RY:
                qc.ry(theta, target_idxs[0])
            case GateType.RZ:
                qc.rz(theta, target_idxs[0])
            # ── Multi-qubit gates ───────────────────────────────────────────
            case GateType.CNOT:
                # controls[0] → targets[0]
                ctrl = control_idxs[0] if control_idxs else target_idxs[0]
                tgt  = target_idxs[0]  if control_idxs else target_idxs[1]
                qc.cx(ctrl, tgt)
            case GateType.CZ:
                ctrl = control_idxs[0] if control_idxs else target_idxs[0]
                tgt  = target_idxs[0]  if control_idxs else target_idxs[1]
                qc.cz(ctrl, tgt)
            case GateType.SWAP:
                qc.swap(target_idxs[0], target_idxs[1])
            case GateType.CCX:
                # Toffoli: two controls, one target
                ctrl0 = control_idxs[0] if len(control_idxs) >= 1 else target_idxs[0]
                ctrl1 = control_idxs[1] if len(control_idxs) >= 2 else target_idxs[1]
                tgt   = target_idxs[0]  if control_idxs else target_idxs[2]
                qc.ccx(ctrl0, ctrl1, tgt)
            case _:
                # Unknown gate type — ignore rather than crash the simulation.
                # The circuit validator should have caught this upstream.
                pass

    return qc


def _statevector_to_basis_amplitudes(sv: np.ndarray, num_qubits: int) -> List[BasisStateAmplitude]:
    """
    Convert a Qiskit statevector (little-endian) to a list of BasisStateAmplitude
    entries in BIG-endian display order (q0 is leftmost in the label).

    Qiskit index `i` → bit-string in little-endian: qubit 0 = LSB.
    Display label: reverse the bits so q0 appears on the left.
    Example (2 qubits):
        Qiskit index 0 → LE bits "00" → display label "|00⟩"  (q0=0, q1=0)
        Qiskit index 1 → LE bits "01" → display label "|10⟩"  (q0=1, q1=0) ← q0 is LSB
        Wait: index 1 = binary "01", LSB=q0=1, next bit=q1=0
              big-endian display = q0 q1 = "10"
        Qiskit index 2 → binary "10" → q0=0, q1=1 → display "01"
        Qiskit index 3 → binary "11" → q0=1, q1=1 → display "11"

    This matches the convention agreed in architecture: big-endian for all API/UI.
    """
    dim = 1 << num_qubits
    amplitudes: List[BasisStateAmplitude] = []
    for i in range(dim):
        amp = complex(sv[i])
        prob = float(abs(amp) ** 2)
        # Build big-endian label: qubit 0 is leftmost
        be_label = "".join(str((i >> k) & 1) for k in range(num_qubits))
        amplitudes.append(BasisStateAmplitude(
            basis=f"|{be_label}⟩",
            amplitude_re=float(amp.real),
            amplitude_im=float(amp.imag),
            probability=prob,
        ))
    return amplitudes


def _compute_entanglement_info(
    sv: np.ndarray,
    num_qubits: int,
    per_qubit: Optional[List[ReducedQubitState]] = None,
) -> EntanglementInfo:
    """
    Detect entanglement using purity of reduced density matrices.

    A qubit is considered entangled (mixed) when its purity < 0.9999.
    We build a simple list of entangled qubit IDs.

    Limitation: this is a bipartite entanglement indicator only.
    It will correctly flag any qubit that shares entanglement with the rest of
    the system, but does not identify specific entangled *pairs* in general
    multi-qubit systems.
    """
    if per_qubit is not None:
        entangled_qubit_ids = [q.qubit_id for q in per_qubit if q.purity < 0.9999]
    else:
        entangled_qubit_ids = []
        for k in range(num_qubits):
            rho = partial_trace_qubit(sv, k, num_qubits)
            purity = float(np.real(np.trace(rho @ rho)))
            if purity < 0.9999:
                entangled_qubit_ids.append(f"q{k}")

    if len(entangled_qubit_ids) >= 2:
        # Build pairs from the entangled set (all combinations)
        pairs = [
            [entangled_qubit_ids[a], entangled_qubit_ids[b]]
            for a in range(len(entangled_qubit_ids))
            for b in range(a + 1, len(entangled_qubit_ids))
        ]
        return EntanglementInfo(is_entangled=True, entangled_pairs=pairs)

    return EntanglementInfo(is_entangled=False, entangled_pairs=[])


def _run_statevector_simulation(circuit: Circuit, up_to_step: Optional[int] = None) -> np.ndarray:
    """
    Core simulation: build a Qiskit circuit, initialise from per-qubit states,
    and return the final statevector as a numpy array.

    Returns a 1-D complex numpy array of length 2^num_qubits.
    """
    qc = _circuit_to_qiskit(circuit, up_to_step=up_to_step)

    # Set initial statevector (handles non-|0⟩ initial states)
    init_sv = _initial_statevector(circuit)
    initial_state = Statevector(init_sv)

    # Evolve through the circuit
    final_state = initial_state.evolve(qc)
    return np.array(final_state.data, dtype=complex)


def _sv_to_simulation_result(
    sv: np.ndarray,
    circuit: Circuit,
    execution_step: Optional[int] = None,
    execution_time_ms: Optional[float] = None,
) -> SimulationResult:
    """Build a fully-populated SimulationResult from a statevector."""
    n = circuit.num_qubits
    qubits_sorted = sorted(circuit.qubits, key=lambda q: q.index)

    statevector = _statevector_to_basis_amplitudes(sv, n)
    per_qubit   = [
        qubit_bloch_from_statevector(sv, q.index, n, q.id)
        for q in qubits_sorted
    ]
    entanglement = _compute_entanglement_info(sv, n, per_qubit=per_qubit)
    full_rho = None
    if n <= 3:
        rho_mat = np.outer(sv, np.conj(sv))
        full_rho = _serialize_density_matrix(rho_mat)

    return SimulationResult(
        circuit_id=circuit.circuit_id,
        circuit_version=circuit.version,
        num_qubits=n,
        statevector=statevector,
        per_qubit=per_qubit,
        entanglement_info=entanglement,
        density_matrix=full_rho,
        execution_step=execution_step,
        execution_time_ms=execution_time_ms,
        simulator_backend="qiskit_statevector",
        provenance="exact_statevector",
    )


def simulate_circuit(circuit: Circuit) -> SimulationResult:
    """
    Perform a full statevector simulation of the circuit.

    Returns:
        SimulationResult with statevector, per-qubit Bloch vectors, and
        entanglement information.

    Raises:
        ValueError:  Invalid qubit reference in a gate.
        RuntimeError: Qiskit simulation failure.
    """
    if circuit.num_qubits == 0:
        raise ValueError("Cannot simulate a circuit with 0 qubits.")

    validate_simulation_resources(circuit)

    t0 = time.perf_counter()
    success = False
    metrics.simulation_started()
    try:
        sv = run_bounded_simulation(lambda: _run_statevector_simulation(circuit))
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        success = True
        return _sv_to_simulation_result(sv, circuit, execution_step=None, execution_time_ms=elapsed_ms)
    finally:
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        metrics.simulation_finished(duration_ms=elapsed_ms, success=success)


def simulate_circuit_steps(circuit: Circuit) -> List[SimulationResult]:
    """
    Simulate the circuit step-by-step, returning one SimulationResult per step.

    A "step" corresponds to a unique gate.step value in the circuit.
    Step 0 = initial state (no gates applied yet).
    Step k = state after applying all gates with gate.step <= k-1.

    Returns:
        List of SimulationResult.  Index 0 is the initial state.
        Length = number_of_unique_steps + 1.
    """
    if circuit.num_qubits == 0:
        raise ValueError("Cannot simulate a circuit with 0 qubits.")

    validate_simulation_resources(circuit)

    def _run_all_steps() -> List[SimulationResult]:
        results: List[SimulationResult] = []
        # Step 0: initial state (no gates applied)
        init_sv = _initial_statevector(circuit)
        results.append(_sv_to_simulation_result(init_sv, circuit, execution_step=0))

        # Find unique steps that contain at least one non-trivial gate
        non_trivial = [
            g for g in circuit.gates
            if g.type not in (GateType.MEASURE, GateType.BARRIER)
        ]
        unique_steps = sorted({g.step for g in non_trivial})

        for i, step in enumerate(unique_steps):
            sv = _run_statevector_simulation(circuit, up_to_step=step)
            results.append(_sv_to_simulation_result(sv, circuit, execution_step=i + 1))

        return results

    t0 = time.perf_counter()
    success = False
    metrics.simulation_started()
    try:
        res = run_bounded_simulation(_run_all_steps)
        success = True
        return res
    finally:
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        metrics.simulation_finished(duration_ms=elapsed_ms, success=success)


def measure_circuit(
    circuit: Circuit,
    shots: int = 1024,
) -> MeasurementResult:
    """
    Perform a sampled measurement of the circuit.

    Uses Qiskit Aer's AerSimulator with the 'qasm_simulator' method.
    Measure gates defined in the circuit are applied; if none exist, all qubits
    are measured implicitly.

    Returns:
        MeasurementResult with counts (big-endian) and empirical probabilities.
    """
    if circuit.num_qubits == 0:
        raise ValueError("Cannot measure a circuit with 0 qubits.")
    if shots < 1 or shots > 100_000:
        raise ValueError("shots must be between 1 and 100000.")

    validate_simulation_resources(circuit, shots=shots)

    def _run_measurement() -> MeasurementResult:
        n = circuit.num_qubits
        qc = _circuit_to_qiskit(circuit)   # statevector gates only

        # Apply measurements: use circuit.measurements or Measure gates if present, else measure all
        measure_qubit_ids = {m.qubit_id for m in circuit.measurements} | {
            t
            for g in circuit.gates
            if g.type == GateType.MEASURE
            for t in g.targets
        }
        qubit_index: dict[str, int] = {q.id: q.index for q in circuit.qubits}

        if measure_qubit_ids:
            from qiskit import ClassicalRegister
            if not qc.cregs:
                qc.add_register(ClassicalRegister(n, "c"))
            for qid in sorted(measure_qubit_ids):
                if qid not in qubit_index:
                    continue
                explicit_cbit = next(
                    (m.classical_bit for m in circuit.measurements if m.qubit_id == qid),
                    qubit_index[qid],
                )
                qc.measure(qubit_index[qid], explicit_cbit)
        else:
            # Measure all qubits
            qc.measure_all()

        # Prepare exact per-qubit initial product state in O(n) single-qubit gates
        # (avoids O(2^n) arbitrary state synthesis during transpile).
        init_qc = QuantumCircuit(n)
        for q in sorted(circuit.qubits, key=lambda item: item.index):
            if q.initial_state == InitialState.ONE:
                init_qc.x(q.index)
            elif q.initial_state == InitialState.PLUS:
                init_qc.h(q.index)
            elif q.initial_state == InitialState.MINUS:
                init_qc.x(q.index)
                init_qc.h(q.index)
        # Compose: initial state prep + circuit gates + measurements
        full_qc = init_qc.compose(qc)

        # Run on AerSimulator
        simulator = AerSimulator(method="automatic")
        from qiskit import transpile  # local import
        compiled = transpile(full_qc, simulator)
        job = simulator.run(compiled, shots=shots)
        result = job.result()
        raw_counts = result.get_counts(compiled)

        # Convert Qiskit's little-endian count keys to big-endian display keys
        # Qiskit count keys are space-separated if multiple registers; strip spaces.
        # Qiskit count keys are already in big-endian format per their own convention.
        # Actually Qiskit get_counts returns keys as strings with MSB on the LEFT,
        # meaning the rightmost character corresponds to qubit 0.
        # We want big-endian display (q0 leftmost), so we reverse the key.
        be_counts: dict[str, int] = {}
        for key, count in raw_counts.items():
            clean_key = key.replace(" ", "")
            be_key = clean_key[::-1]   # reverse: q0 → leftmost
            be_counts[be_key] = be_counts.get(be_key, 0) + count

        total = sum(be_counts.values())
        be_probs = {k: v / total for k, v in be_counts.items()}

        return MeasurementResult(
            run_id=str(uuid.uuid4()),
            circuit_id=circuit.circuit_id,
            circuit_version=circuit.version,
            shots=shots,
            counts=be_counts,
            probabilities=be_probs,
        )

    t0 = time.perf_counter()
    success = False
    metrics.simulation_started()
    try:
        res = run_bounded_simulation(_run_measurement)
        success = True
        return res
    finally:
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        metrics.simulation_finished(duration_ms=elapsed_ms, success=success)
