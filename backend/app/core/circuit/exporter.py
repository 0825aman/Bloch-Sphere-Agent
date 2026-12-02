"""
Validated Circuit, Simulation, and Execution Report Exporter — Phase 5.

Supports:
  - OpenQASM 2.0 (`qiskit.qasm2.dumps`)
  - OpenQASM 3.0 (`qiskit.qasm3.dumps`)
  - Canonical Circuit JSON
  - Authoritative Simulation JSON & CSV
  - Structured Circuit Execution Report (Markdown or JSON + ASCII diagram)

Explicitly emits conversion limitation warnings when features such as non-|0>
initial qubit states, barriers, or mid-circuit measurements require explicit QASM
decomposition or classical register allocation. Never fabricates simulation data.
"""

from __future__ import annotations

import csv
import io
import json
import re
from datetime import datetime, timezone
from typing import Any, Optional

from qiskit import QuantumCircuit
from qiskit import qasm2, qasm3

from app.core.circuit.models import Circuit, GateType, InitialState, ValidationResult
from app.core.circuit.validator import CircuitValidator


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_filename(name: str, ext: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9._-]+", "_", name.strip() or "qubitlab_circuit").strip("_")
    return f"{slug or 'qubitlab_circuit'}.{ext}"


def build_export_qiskit_circuit(circuit: Circuit) -> tuple[QuantumCircuit, list[str]]:
    """
    Translate a canonical Circuit into an export-complete Qiskit QuantumCircuit
    (preserving non-|0> initial state preparation gates, barriers, and explicit
    measurements) and return any conversion warnings.
    """
    n = max(1, circuit.num_qubits)
    has_measure = any(g.type == GateType.MEASURE for g in circuit.gates)
    qc = QuantumCircuit(n, n if has_measure else 0, name=re.sub(r"\W+", "_", circuit.name) or "circuit")
    warnings: list[str] = []

    # 1. Explicit state preparation for non-|0> initial states
    non_zero_init = [q for q in circuit.qubits if q.initial_state != InitialState.ZERO]
    if non_zero_init:
        warnings.append(
            "OpenQASM initializes qubits in |0>; prepended unitary state-preparation "
            "gates for non-|0> initial states: "
            + ", ".join(f"{q.label or q.id}={q.initial_state.value}" for q in non_zero_init)
            + "."
        )
        for q in sorted(non_zero_init, key=lambda item: item.index):
            idx = q.index
            if q.initial_state == InitialState.ONE:
                qc.x(idx)
            elif q.initial_state == InitialState.PLUS:
                qc.h(idx)
            elif q.initial_state == InitialState.MINUS:
                qc.x(idx)
                qc.h(idx)

    qubit_index: dict[str, int] = {q.id: q.index for q in circuit.qubits}
    gates_sorted = sorted(circuit.gates, key=lambda g: (g.step, g.id))

    saw_measure = False
    mid_circuit_gate_after_measure = False
    for gate in gates_sorted:
        if saw_measure and gate.type not in (GateType.MEASURE, GateType.BARRIER):
            mid_circuit_gate_after_measure = True

        target_idxs = [qubit_index[t] for t in gate.targets if t in qubit_index]
        control_idxs = [qubit_index[c] for c in gate.controls if c in qubit_index]
        p = gate.parameters
        theta = p.theta if p.theta is not None else 1.5707963267948966

        match gate.type:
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
                warnings.append(
                    "SXdg gates may be decomposed or declared as custom definitions in OpenQASM 2.0."
                )
            case GateType.I:
                qc.id(target_idxs[0])
            case GateType.RX:
                qc.rx(theta, target_idxs[0])
            case GateType.RY:
                qc.ry(theta, target_idxs[0])
            case GateType.RZ:
                qc.rz(theta, target_idxs[0])
            case GateType.CNOT:
                ctrl = control_idxs[0] if control_idxs else target_idxs[0]
                tgt = target_idxs[0] if control_idxs else target_idxs[1]
                qc.cx(ctrl, tgt)
            case GateType.CZ:
                ctrl = control_idxs[0] if control_idxs else target_idxs[0]
                tgt = target_idxs[0] if control_idxs else target_idxs[1]
                qc.cz(ctrl, tgt)
            case GateType.SWAP:
                qc.swap(target_idxs[0], target_idxs[1])
            case GateType.CCX:
                ctrl0 = control_idxs[0] if len(control_idxs) >= 1 else target_idxs[0]
                ctrl1 = control_idxs[1] if len(control_idxs) >= 2 else target_idxs[1]
                tgt = target_idxs[0] if control_idxs else target_idxs[2]
                qc.ccx(ctrl0, ctrl1, tgt)
            case GateType.BARRIER:
                if target_idxs:
                    qc.barrier(*target_idxs)
                else:
                    qc.barrier()
            case GateType.MEASURE:
                saw_measure = True
                for tidx in target_idxs:
                    qc.measure(tidx, tidx)

    if mid_circuit_gate_after_measure:
        warnings.append(
            "Circuit contains gates placed after a measurement; statevector simulation skips measurements, "
            "whereas hardware QASM execution measures mid-circuit."
        )

    # Deduplicate warnings while preserving order
    unique_warnings = list(dict.fromkeys(warnings))
    return qc, unique_warnings


def export_circuit_payload(
    circuit: Circuit,
    export_format: str,
    validation: Optional[ValidationResult] = None,
) -> dict[str, Any]:
    """
    Export circuit in `openqasm2`, `openqasm3`, or `json` format.
    """
    fmt = export_format.lower().strip()
    val = validation or CircuitValidator().validate(circuit)
    warnings: list[str] = [w.message for w in val.warnings]

    if fmt == "json":
        payload = {
            "schema_version": "qubitlab.circuit.v5",
            "exported_at": _utcnow_iso(),
            "circuit": circuit.model_dump(mode="json"),
            "validation": val.model_dump(mode="json"),
        }
        return {
            "format": "json",
            "filename": _safe_filename(f"{circuit.name}_v{circuit.version}", "json"),
            "media_type": "application/json",
            "content": json.dumps(payload, indent=2),
            "warnings": warnings,
            "is_valid": val.is_valid,
            "circuit_version": circuit.version,
        }

    if not val.is_valid:
        raise ValueError(
            "Circuit failed structural validation and cannot be exported to OpenQASM: "
            + "; ".join(e.message for e in val.errors)
        )

    qc, conv_warnings = build_export_qiskit_circuit(circuit)
    all_warnings = list(dict.fromkeys(warnings + conv_warnings))

    if fmt in ("openqasm2", "qasm2"):
        content = qasm2.dumps(qc)
        return {
            "format": "openqasm2",
            "filename": _safe_filename(f"{circuit.name}_v{circuit.version}", "qasm"),
            "media_type": "text/plain",
            "content": content,
            "warnings": all_warnings,
            "is_valid": val.is_valid,
            "circuit_version": circuit.version,
        }

    if fmt in ("openqasm3", "qasm3"):
        content = qasm3.dumps(qc)
        return {
            "format": "openqasm3",
            "filename": _safe_filename(f"{circuit.name}_v{circuit.version}_qasm3", "qasm"),
            "media_type": "text/plain",
            "content": content,
            "warnings": all_warnings,
            "is_valid": val.is_valid,
            "circuit_version": circuit.version,
        }

    raise ValueError(f"Unsupported circuit export format: {export_format!r}")


def export_simulation_payload(
    circuit: Circuit,
    export_format: str,
    sim_result: Optional[dict[str, Any]],
    measurement_result: Optional[dict[str, Any]],
    is_stale: bool = False,
) -> dict[str, Any]:
    """
    Export authoritative simulation and measurement results in `json` or `csv`.
    """
    fmt = export_format.lower().strip()
    if sim_result is None and measurement_result is None:
        raise ValueError("No simulation or measurement results exist for this circuit yet.")

    warnings: list[str] = []
    if is_stale:
        warnings.append(
            f"Latest simulation results belong to an older circuit version than current v{circuit.version}."
        )

    if fmt == "json":
        payload = {
            "schema_version": "qubitlab.simulation.v5",
            "exported_at": _utcnow_iso(),
            "circuit_id": circuit.circuit_id,
            "circuit_name": circuit.name,
            "circuit_version": circuit.version,
            "is_stale": is_stale,
            "statevector_result": sim_result,
            "measurement_result": measurement_result,
            "warnings": warnings,
        }
        return {
            "format": "json",
            "filename": _safe_filename(f"{circuit.name}_v{circuit.version}_simulation", "json"),
            "media_type": "application/json",
            "content": json.dumps(payload, indent=2),
            "warnings": warnings,
            "is_stale": is_stale,
        }

    if fmt == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow([
            "record_type",
            "provenance",
            "basis_or_qubit",
            "amplitude_re",
            "amplitude_im",
            "probability_or_purity",
            "shots_or_counts",
            "bloch_x",
            "bloch_y",
            "bloch_z",
        ])
        if sim_result is not None:
            for item in sim_result.get("statevector", []):
                writer.writerow([
                    "basis_amplitude",
                    "exact_statevector",
                    item.get("basis", ""),
                    item.get("amplitude_re", 0.0),
                    item.get("amplitude_im", 0.0),
                    item.get("probability", 0.0),
                    "",
                    "",
                    "",
                    "",
                ])
            for rq in sim_result.get("per_qubit", []):
                bloch = rq.get("bloch_vector", {})
                writer.writerow([
                    "reduced_qubit",
                    "derived_reduced_state",
                    rq.get("qubit_id", ""),
                    "",
                    "",
                    rq.get("purity", 1.0),
                    "",
                    bloch.get("x", 0.0),
                    bloch.get("y", 0.0),
                    bloch.get("z", 1.0),
                ])
        if measurement_result is not None:
            shots = max(1, int(measurement_result.get("shots", 1)))
            for basis, count in measurement_result.get("counts", {}).items():
                writer.writerow([
                    "measurement_count",
                    "sampled_measurement",
                    basis,
                    "",
                    "",
                    round(float(count) / shots, 6),
                    count,
                    "",
                    "",
                    "",
                ])
        return {
            "format": "csv",
            "filename": _safe_filename(f"{circuit.name}_v{circuit.version}_simulation", "csv"),
            "media_type": "text/csv",
            "content": buf.getvalue(),
            "warnings": warnings,
            "is_stale": is_stale,
        }

    raise ValueError(f"Unsupported simulation export format: {export_format!r}")


def export_execution_report(
    circuit: Circuit,
    export_format: str,
    validation: ValidationResult,
    sim_result: Optional[dict[str, Any]] = None,
    measurement_result: Optional[dict[str, Any]] = None,
    history_entries: Optional[list[dict[str, Any]]] = None,
    agent_executions: Optional[list[dict[str, Any]]] = None,
    is_stale: bool = False,
) -> dict[str, Any]:
    """
    Generate a structured Circuit Execution Report (Markdown with ASCII diagram,
    or structured JSON) from authoritative DB and Qiskit records only.
    """
    fmt = export_format.lower().strip()
    qc, qasm_warnings = build_export_qiskit_circuit(circuit)
    diagram_text = str(qc.draw(output="text", fold=-1))

    warnings = list(
        dict.fromkeys([w.message for w in validation.warnings] + qasm_warnings)
    )
    if is_stale:
        warnings.append(
            f"Simulation evidence reflects a previous circuit version (current circuit is v{circuit.version})."
        )

    history = history_entries or []
    executions = agent_executions or []

    if fmt == "json":
        report_obj = {
            "schema_version": "qubitlab.report.v5",
            "generated_at": _utcnow_iso(),
            "circuit": circuit.model_dump(mode="json"),
            "ascii_diagram": diagram_text,
            "validation": validation.model_dump(mode="json"),
            "simulation": sim_result,
            "measurement": measurement_result,
            "is_stale": is_stale,
            "history_summary": history[:15],
            "agent_executions_summary": executions[:10],
            "warnings": warnings,
        }
        return {
            "format": "json",
            "filename": _safe_filename(f"{circuit.name}_v{circuit.version}_report", "json"),
            "media_type": "application/json",
            "content": json.dumps(report_obj, indent=2),
            "warnings": warnings,
        }

    if fmt in ("markdown", "md"):
        lines: list[str] = [
            f"# QubitLab Execution Report — {circuit.name} (v{circuit.version})",
            "",
            f"- **Circuit ID:** `{circuit.circuit_id}`",
            f"- **Qubits:** {circuit.num_qubits} | **Gates:** {len(circuit.gates)} | **Validation:** {'VALID' if validation.is_valid else 'INVALID'}",
            f"- **Generated At:** {_utcnow_iso()}",
            "",
            "## Circuit Diagram",
            "```text",
            diagram_text,
            "```",
            "",
            "## Qubits & Initial States",
        ]
        for q in sorted(circuit.qubits, key=lambda item: item.index):
            lines.append(f"- `{q.id}` (index {q.index}, label `{q.label}`): initial `{q.initial_state.value}`")

        lines.extend(["", "## Gate Sequence"])
        if not circuit.gates:
            lines.append("- _Empty circuit (no gates applied)._")
        else:
            for g in sorted(circuit.gates, key=lambda item: (item.step, item.id)):
                ctrl = f", controls={g.controls}" if g.controls else ""
                theta = f", theta={g.parameters.theta:.4f}" if g.parameters.theta is not None else ""
                lines.append(f"- step {g.step}: `{g.type.value}` targets={g.targets}{ctrl}{theta}")

        lines.extend(["", "## Validation & Conversion Notes"])
        if validation.errors:
            for err in validation.errors:
                lines.append(f"- **ERROR ({err.code}):** {err.message}")
        if warnings:
            for warn in warnings:
                lines.append(f"- **Note/Warning:** {warn}")
        if not validation.errors and not warnings:
            lines.append("- No validation errors or export warnings.")

        lines.extend(["", "## Authoritative Simulation Evidence"])
        if sim_result:
            ent = sim_result.get("entanglement_info", {})
            lines.extend([
                f"- **Provenance:** `{sim_result.get('provenance', 'exact_statevector')}` | **Simulator:** `{sim_result.get('simulator_backend', 'qiskit_aer_statevector')}`",
                f"- **Simulated Circuit Version:** v{sim_result.get('circuit_version', '?')} ({'STALE' if is_stale else 'CURRENT'})",
                f"- **Entangled:** {'Yes' if ent.get('is_entangled') else 'No'} {ent.get('entangled_pairs', [])}",
                "",
                "| Basis | Probability | Amplitude |",
                "|---|---:|---|",
            ])
            sv_items = sim_result.get("statevector", [])
            for item in sv_items:
                prob = float(item.get("probability", 0.0))
                if prob > 1e-6 or len(sv_items) <= 8:
                    re_val = float(item.get("amplitude_re", 0.0))
                    im_val = float(item.get("amplitude_im", 0.0))
                    lines.append(f"| `{item.get('basis')}` | {prob * 100:.2f}% | {re_val:+.4f}{im_val:+.4f}i |")
        else:
            lines.append("- _No statevector simulation result recorded yet._")

        if measurement_result:
            shots = max(1, int(measurement_result.get("shots", 1)))
            lines.extend([
                "",
                f"### Sampled Measurement Outcomes (`shots={shots}`, provenance=`sampled_measurement`)",
            ])
            for basis, cnt in sorted(measurement_result.get("counts", {}).items()):
                lines.append(f"- `{basis}`: {cnt} / {shots} ({(cnt / shots) * 100:.2f}%)")

        lines.extend(["", "## Version History (Recent)"])
        if history:
            for h in history[:10]:
                lines.append(
                    f"- v{h.get('from_version')} -> v{h.get('to_version')} [{h.get('actor', 'user')}] `{h.get('action')}`: {h.get('summary')}"
                )
        else:
            lines.append("- _No recorded mutations._")

        lines.extend(["", "## Agent Execution Trace Summary"])
        if executions:
            for ex in executions[:10]:
                lines.append(
                    f"- `{ex.get('execution_id')}` status=`{ex.get('status')}` v{ex.get('circuit_version_start')}->v{ex.get('circuit_version_end') or ex.get('circuit_version_start')}: {ex.get('user_message')}"
                )
        else:
            lines.append("- _No agent executions recorded._")

        return {
            "format": "markdown",
            "filename": _safe_filename(f"{circuit.name}_v{circuit.version}_report", "md"),
            "media_type": "text/markdown",
            "content": "\n".join(lines) + "\n",
            "warnings": warnings,
        }

    raise ValueError(f"Unsupported report export format: {export_format!r}")
