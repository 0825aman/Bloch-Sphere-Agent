import type { GateTypeName } from '../types/circuit'
import type { ResourceCategory } from '../store/uiStore'

export interface StarterGateSpec {
  gate_type: GateTypeName
  target_index: number
  step: number
  control_index?: number
  parameters?: { theta?: number; phi?: number; lam?: number }
}

export interface StarterCircuitTemplate {
  id: string
  name: string
  category: ResourceCategory
  numQubits: number
  description: string
  gates: StarterGateSpec[]
}

export interface TutorialDocumentation {
  concept: string
  formula: string
  gateSequence: string
  steps: string[]
  expectedOutcome: string
  nextExperiment: string
}

export interface ApiEndpointSpec {
  method: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE' | 'WS'
  path: string
  summary: string
}

export interface ApiReferenceDocumentation {
  baseUrlNote: string
  endpoints: ApiEndpointSpec[]
  requestExample: { title: string; payload: string }
  responseExample: { title: string; payload: string }
}

export interface LearningResource {
  id: string
  category: ResourceCategory
  kind: 'Tutorial' | 'Documentation' | 'API Reference' | 'Research'
  title: string
  summary: string
  meta: string
  targetView: 'composer' | 'learn' | 'workloads'
  starterId?: string
  tutorialDocs?: TutorialDocumentation
  apiDocs?: ApiReferenceDocumentation
}

export interface ResearchHighlight {
  id: string
  category: ResourceCategory
  title: string
  summary: string
  meta: string
}

export const CATEGORY_INFO: Record<
  ResourceCategory,
  { label: string; fullName: string; intro: string }
> = {
  QIS: {
    label: 'QIS',
    fullName: 'Quantum Information Science',
    intro:
      'Construct unitary circuits, inspect reduced single-qubit Bloch vectors via partial trace, and verify entanglement with exact statevector simulation.',
  },
  Opt: {
    label: 'Opt',
    fullName: 'Quantum Optimization',
    intro:
      'Explore variational ansatz layers using parameterized Rx, Ry, and Rz rotations coupled with entangling CNOT and CZ ladders.',
  },
  Sim: {
    label: 'Sim',
    fullName: 'Quantum Simulation',
    intro:
      'Step gate-by-gate through multi-qubit state evolution, track complex amplitudes, and compare sampled shot counts against ideal probabilities.',
  },
  ML: {
    label: 'ML',
    fullName: 'AI-Assisted Circuit Analysis',
    intro:
      'Query QubitLab’s LangGraph AI assistant backed by 20 Qiskit-grounded tools, human-in-the-loop mutation approvals, and live execution traceability.',
  },
}

export const STARTER_TEMPLATES: StarterCircuitTemplate[] = [
  {
    id: 'bell-phi-plus',
    name: 'Bell State |Φ+⟩',
    category: 'QIS',
    numQubits: 2,
    description: 'Maximally entangled two-qubit state via Hadamard on q0 followed by CNOT(q0 → q1).',
    gates: [
      { gate_type: 'H', target_index: 0, step: 0 },
      { gate_type: 'CNOT', target_index: 1, control_index: 0, step: 1 },
    ],
  },
  {
    id: 'bell-singlet',
    name: 'Bell Singlet |Ψ-⟩',
    category: 'QIS',
    numQubits: 2,
    description: 'Antisymmetric Bell singlet with opposite spin correlations and relative minus phase.',
    gates: [
      { gate_type: 'X', target_index: 0, step: 0 },
      { gate_type: 'X', target_index: 1, step: 0 },
      { gate_type: 'H', target_index: 0, step: 1 },
      { gate_type: 'CNOT', target_index: 1, control_index: 0, step: 2 },
    ],
  },
  {
    id: 'superdense-11',
    name: 'Superdense Coding (11)',
    category: 'QIS',
    numQubits: 2,
    description: 'Transmit two classical bits (11) using one shared ebit plus Z and X Pauli encodings.',
    gates: [
      { gate_type: 'H', target_index: 0, step: 0 },
      { gate_type: 'CNOT', target_index: 1, control_index: 0, step: 1 },
      { gate_type: 'Z', target_index: 0, step: 2 },
      { gate_type: 'X', target_index: 0, step: 3 },
      { gate_type: 'CNOT', target_index: 1, control_index: 0, step: 4 },
      { gate_type: 'H', target_index: 0, step: 5 },
    ],
  },
  {
    id: 'variational-layer',
    name: 'Variational Ansatz Layer',
    category: 'Opt',
    numQubits: 2,
    description: 'Parameterized RY/RZ rotations paired with an entangling CZ gate for QAOA/VQE exploration.',
    gates: [
      { gate_type: 'RY', target_index: 0, step: 0, parameters: { theta: Math.PI / 2 } },
      { gate_type: 'RY', target_index: 1, step: 0, parameters: { theta: Math.PI / 4 } },
      { gate_type: 'CZ', target_index: 1, control_index: 0, step: 1 },
    ],
  },
  {
    id: 'bloch-tour',
    name: 'Bloch Rotation Tour',
    category: 'Opt',
    numQubits: 1,
    description: 'Chain RX(π/2), RY(π/3), and RZ(π/4) rotations to steer a single qubit onto the equator.',
    gates: [
      { gate_type: 'RX', target_index: 0, step: 0, parameters: { theta: Math.PI / 2 } },
      { gate_type: 'RY', target_index: 0, step: 1, parameters: { theta: Math.PI / 3 } },
      { gate_type: 'RZ', target_index: 0, step: 2, parameters: { theta: Math.PI / 4 } },
    ],
  },
  {
    id: 'qaoa-maxcut',
    name: '1-Layer QAOA MaxCut',
    category: 'Opt',
    numQubits: 2,
    description: 'Single QAOA alternating operator ansatz on a 2-node edge using CNOT–RZ–CNOT cost and RX mixer.',
    gates: [
      { gate_type: 'H', target_index: 0, step: 0 },
      { gate_type: 'H', target_index: 1, step: 0 },
      { gate_type: 'CNOT', target_index: 1, control_index: 0, step: 1 },
      { gate_type: 'RZ', target_index: 1, step: 2, parameters: { theta: Math.PI / 2 } },
      { gate_type: 'CNOT', target_index: 1, control_index: 0, step: 3 },
      { gate_type: 'RX', target_index: 0, step: 4, parameters: { theta: Math.PI / 4 } },
      { gate_type: 'RX', target_index: 1, step: 4, parameters: { theta: Math.PI / 4 } },
    ],
  },
  {
    id: 'hea-3q',
    name: '3-Qubit Hardware-Efficient Ansatz',
    category: 'Opt',
    numQubits: 3,
    description: 'Layered RY rotations, linear CNOT entanglement ladder, and terminal RZ phase layer across 3 qubits.',
    gates: [
      { gate_type: 'RY', target_index: 0, step: 0, parameters: { theta: Math.PI / 3 } },
      { gate_type: 'RY', target_index: 1, step: 0, parameters: { theta: Math.PI / 3 } },
      { gate_type: 'RY', target_index: 2, step: 0, parameters: { theta: Math.PI / 3 } },
      { gate_type: 'CNOT', target_index: 1, control_index: 0, step: 1 },
      { gate_type: 'CNOT', target_index: 2, control_index: 1, step: 2 },
      { gate_type: 'RZ', target_index: 0, step: 3, parameters: { theta: Math.PI / 2 } },
      { gate_type: 'RZ', target_index: 1, step: 3, parameters: { theta: Math.PI / 2 } },
      { gate_type: 'RZ', target_index: 2, step: 3, parameters: { theta: Math.PI / 2 } },
    ],
  },
  {
    id: 'ghz-3',
    name: '3-Qubit GHZ State',
    category: 'Sim',
    numQubits: 3,
    description: 'Greenberger–Horne–Zeilinger state demonstrating multipartite entanglement across 3 qubits.',
    gates: [
      { gate_type: 'H', target_index: 0, step: 0 },
      { gate_type: 'CNOT', target_index: 1, control_index: 0, step: 1 },
      { gate_type: 'CNOT', target_index: 2, control_index: 1, step: 2 },
    ],
  },
  {
    id: 'swap-3cnot',
    name: '3-CNOT Qubit Swap',
    category: 'Sim',
    numQubits: 2,
    description: 'Exchange the quantum state of q0 (|-⟩) onto q1 (|0⟩) without a native SWAP gate.',
    gates: [
      { gate_type: 'X', target_index: 0, step: 0 },
      { gate_type: 'H', target_index: 0, step: 1 },
      { gate_type: 'CNOT', target_index: 1, control_index: 0, step: 2 },
      { gate_type: 'CNOT', target_index: 0, control_index: 1, step: 3 },
      { gate_type: 'CNOT', target_index: 1, control_index: 0, step: 4 },
    ],
  },
  {
    id: 't-phase-entangle',
    name: 'Non-Clifford T-Gate Entangler',
    category: 'Sim',
    numQubits: 2,
    description: 'Inject a π/4 non-Clifford phase with the T gate before entangling q0 and q1.',
    gates: [
      { gate_type: 'H', target_index: 0, step: 0 },
      { gate_type: 'T', target_index: 0, step: 1 },
      { gate_type: 'CNOT', target_index: 1, control_index: 0, step: 2 },
    ],
  },
  {
    id: 'superposition-phase',
    name: 'Phase & Interference',
    category: 'ML',
    numQubits: 1,
    description: 'Trace H → S → H interference trajectories around the Bloch sphere and inspect purity with the AI agent.',
    gates: [
      { gate_type: 'H', target_index: 0, step: 0 },
      { gate_type: 'S', target_index: 0, step: 1 },
      { gate_type: 'H', target_index: 0, step: 2 },
    ],
  },
  {
    id: 'deutsch-jozsa',
    name: 'Deutsch–Jozsa Balanced Oracle',
    category: 'ML',
    numQubits: 2,
    description: 'Distinguish a balanced CNOT oracle from a constant function in a single oracle evaluation.',
    gates: [
      { gate_type: 'X', target_index: 1, step: 0 },
      { gate_type: 'H', target_index: 0, step: 1 },
      { gate_type: 'H', target_index: 1, step: 1 },
      { gate_type: 'CNOT', target_index: 1, control_index: 0, step: 2 },
      { gate_type: 'H', target_index: 0, step: 3 },
    ],
  },
  {
    id: 'phase-kickback',
    name: 'CZ Phase Kickback',
    category: 'ML',
    numQubits: 2,
    description: 'Observe controlled-Z phase kickback flipping control q0 when target q1 is prepared in |1⟩.',
    gates: [
      { gate_type: 'H', target_index: 0, step: 0 },
      { gate_type: 'X', target_index: 1, step: 0 },
      { gate_type: 'CZ', target_index: 1, control_index: 0, step: 1 },
      { gate_type: 'H', target_index: 0, step: 2 },
    ],
  },
]

export const PLATFORM_RESOURCES: LearningResource[] = [
  {
    id: 'res-bell-tutorial',
    category: 'QIS',
    kind: 'Tutorial',
    title: 'Build and Verify a Bell State',
    summary: 'Load a two-qubit H + CNOT circuit, inspect bipartite purity (0.5), and verify 50/50 |00⟩ / |11⟩ outcomes.',
    meta: '2 qubits · Interactive Composer template',
    targetView: 'composer',
    starterId: 'bell-phi-plus',
    tutorialDocs: {
      concept:
        'A Bell state is the canonical maximally entangled 2-qubit state. Applying Hadamard creates an equal superposition on q0, and CNOT correlates q1 so neither qubit retains an independent pure state.',
      formula: '|Φ+⟩ = (|00⟩ + |11⟩) / √2   |   Tr(ρ₀²) = Tr(ρ₁²) = 0.500',
      gateSequence: 'step 0: H(q0)  →  step 1: CNOT(q0 → q1)',
      steps: [
        'Initialize |00⟩ and apply H on q0 to obtain (|00⟩ + |10⟩) / √2 (wire order |q0 q1⟩).',
        'Apply CNOT(q0 → q1) so the |10⟩ branch flips q1 to |11⟩ while |00⟩ stays unchanged.',
        'Run Simulate and check Reduced Qubits: both Bloch vectors collapse to (0, 0, 0) at purity 0.5.',
      ],
      expectedOutcome:
        'Amplitudes: |00⟩ = 0.707 + 0i (p = 0.50), |11⟩ = 0.707 + 0i (p = 0.50); Entangled = True; single-qubit purity = 0.500.',
      nextExperiment:
        'Insert a Z gate on q0 at step 2 to convert |Φ+⟩ into |Φ-⟩ and compare relative phase in Statevector view.',
    },
  },
  {
    id: 'res-bell-singlet',
    category: 'QIS',
    kind: 'Tutorial',
    title: 'Antisymmetric Bell Singlet (|Ψ-⟩)',
    summary: 'Prepare the rotationally invariant Bell singlet with X initialization, Hadamard, and CNOT anti-correlation.',
    meta: '2 qubits · Entanglement & Relative Phase',
    targetView: 'composer',
    starterId: 'bell-singlet',
    tutorialDocs: {
      concept:
        'Unlike |Φ+⟩ where both qubits always match, the singlet |Ψ-⟩ has total spin zero: whenever one qubit is measured as |0⟩, the other is guaranteed to be |1⟩ with an antisymmetric minus sign.',
      formula: '|Ψ-⟩ = (|01⟩ − |10⟩) / √2   |   Bloch(q0) = Bloch(q1) = (0, 0, 0)',
      gateSequence: 'step 0: X(q0), X(q1)  →  step 1: H(q0)  →  step 2: CNOT(q0 → q1)',
      steps: [
        'Flip both qubits to |11⟩ using X(q0) and X(q1) in parallel at step 0.',
        'Apply H(q0) to produce (|01⟩ − |11⟩) / √2 while preserving the negative phase on |11⟩.',
        'Apply CNOT(q0 → q1) to flip |11⟩ → |10⟩, yielding (|01⟩ − |10⟩) / √2.',
      ],
      expectedOutcome:
        'Amplitudes: |01⟩ = +0.707 (p = 0.50), |10⟩ = −0.707 (p = 0.50); Entangled = True; single-qubit purity = 0.500.',
      nextExperiment:
        'Ask the AI Inspector why |01⟩ and |10⟩ carry opposite signs even though both have 50% measurement probability.',
    },
  },
  {
    id: 'res-superdense',
    category: 'QIS',
    kind: 'Tutorial',
    title: 'Superdense Coding Two-Bit Protocol',
    summary: 'Encode two classical bits (11) onto a single qubit of a shared Bell pair and decode deterministically.',
    meta: '2 qubits · Entangle → Encode → Decode',
    targetView: 'composer',
    starterId: 'superdense-11',
    tutorialDocs: {
      concept:
        'Superdense coding shows how one shared entangled Bell pair lets Alice communicate two classical bits (00, 01, 10, or 11) by applying a single-qubit Pauli operation before Bob reverses the Bell circuit.',
      formula: 'H(q0)·CNOT · [X(q0)Z(q0)] · CNOT·H(q0) |00⟩ = −|11⟩',
      gateSequence: 'H(q0) → CNOT(q0→q1) → Z(q0) → X(q0) → CNOT(q0→q1) → H(q0)',
      steps: [
        'Steps 0–1 prepare the shared Bell pair (|00⟩ + |11⟩) / √2 across Alice (q0) and Bob (q1).',
        'Steps 2–3 encode classical message "11" by applying Z(q0) followed by X(q0) (converting |Φ+⟩ up to global phase to |Ψ-⟩).',
        'Steps 4–5 uncompute entanglement with CNOT(q0 → q1) and H(q0), disentangling both wires into |11⟩.',
      ],
      expectedOutcome:
        'Amplitude: |11⟩ = −1.000 + 0i (p = 1.00); Entangled = False; both Bloch vectors point to −Z (0, 0, −1) with purity 1.000.',
      nextExperiment:
        'Delete Z(q0) or X(q0) in Composer and re-simulate to observe deterministic decoding of messages "01", "10", and "00".',
    },
  },
  {
    id: 'res-bloch-tour',
    category: 'Opt',
    kind: 'Tutorial',
    title: 'Bloch Sphere Rotation Tour (Rx, Ry, Rz)',
    summary: 'Compose parameterized X, Y, and Z-axis rotations on a single qubit and verify exact Bloch coordinates.',
    meta: '1 qubit · Parametric Bloch Geometry',
    targetView: 'composer',
    starterId: 'bloch-tour',
    tutorialDocs: {
      concept:
        'Any single-qubit unitary can be decomposed into axis rotations Rx(θ), Ry(θ), and Rz(θ). Each rotation turns the Bloch state vector by θ radians about its corresponding Cartesian axis.',
      formula: 'Rz(π/4) · Ry(π/3) · Rx(π/2) |0⟩   →   Bloch = (0.707, −0.707, 0.000)',
      gateSequence: 'step 0: RX(q0, π/2)  →  step 1: RY(q0, π/3)  →  step 2: RZ(q0, π/4)',
      steps: [
        'RX(π/2) rotates |0⟩ (+Z pole) by 90° around +X down onto the −Y equator (|−i⟩).',
        'RY(π/3) rotates around the Y axis, which leaves the eigenvector along −Y invariant on the equator.',
        'RZ(π/4) sweeps the state 45° counterclockwise in the X–Y plane to (+0.707, −0.707, 0).',
      ],
      expectedOutcome:
        'Amplitudes: |0⟩ = 0.701 + 0.092i (p = 0.50), |1⟩ = 0.561 − 0.430i (p = 0.50); Entangled = False; purity = 1.000; Bloch = (0.707, −0.707, 0).',
      nextExperiment:
        'Edit RY(θ) in the Composer parameter inspector to observe how tipping off the −Y eigenaxis shifts |0⟩ vs |1⟩ probabilities.',
    },
  },
  {
    id: 'res-qaoa-maxcut',
    category: 'Opt',
    kind: 'Tutorial',
    title: '1-Layer QAOA MaxCut Mixer & Cost',
    summary: 'Run a p = 1 Quantum Approximate Optimization Algorithm layer combining Ising ZZ cost and transverse-field RX mixer.',
    meta: '2 qubits · Variational Optimization',
    targetView: 'composer',
    starterId: 'qaoa-maxcut',
    tutorialDocs: {
      concept:
        'QAOA alternates between a problem cost unitary exp(−i γ Z₀Z₁ / 2) — implemented identically by CNOT–RZ(γ)–CNOT — and a transverse-field mixer RX(β) across every qubit.',
      formula: 'U(γ, β) = RX⊗RX(π/4) · CNOT · (I⊗RZ(π/2)) · CNOT · H⊗H |00⟩',
      gateSequence: 'H(q0,q1) → CNOT(q0→q1) → RZ(q1, π/2) → CNOT(q0→q1) → RX(q0,q1, π/4)',
      steps: [
        'Prepare the uniform 2-qubit superposition (|00⟩ + |01⟩ + |10⟩ + |11⟩)/2 using H on q0 and q1.',
        'Encode the ZZ interaction cost via CNOT(q0 → q1), RZ(q1, π/2), CNOT(q0 → q1).',
        'Apply the uniform transverse mixer RX(π/4) on both qubits to interfere candidate cut bitstrings.',
      ],
      expectedOutcome:
        'At γ = π/2, β = π/4: |00⟩ = 0.50 − 0.50i (p = 0.50), |11⟩ = 0.50 − 0.50i (p = 0.50); Entangled = True; qubit purity = 0.500.',
      nextExperiment:
        'Change RX(π/4) to RX(−π/4) on both qubits in Composer to shift interference onto the cut solutions |01⟩ and |10⟩.',
    },
  },
  {
    id: 'res-hea-3q',
    category: 'Opt',
    kind: 'Tutorial',
    title: '3-Qubit Hardware-Efficient Ansatz',
    summary: 'Explore a multi-parameter VQE ansatz block pairing RY rotations, linear CNOT entanglement, and RZ phases.',
    meta: '3 qubits · VQE Ansatz Block',
    targetView: 'composer',
    starterId: 'hea-3q',
    tutorialDocs: {
      concept:
        'Hardware-efficient ansatz circuits alternate shallow single-qubit rotation layers with nearest-neighbor CNOT chains so variational algorithms fit directly onto planar qubit topologies.',
      formula: 'RZ⊗³(π/2) · CNOT₁₂ · CNOT₀₁ · RY⊗³(π/3) |000⟩',
      gateSequence: 'RY(q0..q2, π/3) → CNOT(q0→q1) → CNOT(q1→q2) → RZ(q0..q2, π/2)',
      steps: [
        'Initialize biased superpositions across q0, q1, q2 with parallel RY(π/3) rotations (cos²(π/6) = 75% |0⟩ amplitude weight).',
        'Chain CNOT(q0 → q1) and CNOT(q1 → q2) sequentially to build non-trivial multipartite entanglement.',
        'Attach RZ(π/2) gates across all three wires to introduce basis-dependent complex relative phases.',
      ],
      expectedOutcome:
        'All 8 computational basis states remain populated (dominant |000⟩ p ≈ 0.422); Entangled = True; unequal purities (q0: 0.906, q1: 0.813, q2: 0.883).',
      nextExperiment:
        'Sweep any RY angle from π/3 toward π/2 and inspect how middle qubit q1’s reduced purity responds to stronger entanglement.',
    },
  },
  {
    id: 'res-ghz-step',
    category: 'Sim',
    kind: 'Tutorial',
    title: 'Step-by-Step Multi-Qubit Execution',
    summary: 'Trace intermediate 3-qubit GHZ statevectors after every gate layer using Qiskit Aer statevector snapshots.',
    meta: '3 qubits · Step Simulator',
    targetView: 'composer',
    starterId: 'ghz-3',
    tutorialDocs: {
      concept:
        'A 3-qubit Greenberger–Horne–Zeilinger state extends Bell entanglement to three parties. Unlike W states, losing or measuring any single qubit leaves the remaining two completely mixed with zero entanglement.',
      formula: '|GHZ⟩ = (|000⟩ + |111⟩) / √2   |   Tr(ρᵢ²) = 0.500 ∀ i ∈ {0, 1, 2}',
      gateSequence: 'step 0: H(q0)  →  step 1: CNOT(q0 → q1)  →  step 2: CNOT(q1 → q2)',
      steps: [
        'Step 0 (H on q0): yields separable state (|000⟩ + |100⟩) / √2; only q0 is in |+⟩.',
        'Step 1 (CNOT q0 → q1): entangles q0 and q1 into (|000⟩ + |110⟩) / √2 while q2 remains factorized in |0⟩.',
        'Step 2 (CNOT q1 → q2): spreads correlation onto q2, yielding (|000⟩ + |111⟩) / √2.',
      ],
      expectedOutcome:
        'Amplitudes: |000⟩ = 0.707 (p = 0.50), |111⟩ = 0.707 (p = 0.50); Entangled = True; all three Bloch vectors equal (0, 0, 0).',
      nextExperiment:
        'Open the Step Trace panel in Composer to step backward from step 2 to step 0 and watch q2 decouple back to purity 1.0.',
    },
  },
  {
    id: 'res-swap-3cnot',
    category: 'Sim',
    kind: 'Tutorial',
    title: 'Qubit Swap via 3-CNOT Decomposition',
    summary: 'Compile a state swap between q0 and q1 using three alternating CNOT gates and inspect wire transport.',
    meta: '2 qubits · Gate Compilation',
    targetView: 'composer',
    starterId: 'swap-3cnot',
    tutorialDocs: {
      concept:
        'Native hardware architectures typically expose controlled-NOT rather than primitive SWAP gates. Three alternating CNOTs exchange arbitrary quantum states — including phases and superpositions — without intermediate measurement.',
      formula: 'CNOT₀₁ · CNOT₁₀ · CNOT₀₁ (|−⟩ ⊗ |0⟩) = |0⟩ ⊗ |−⟩ = (|00⟩ − |01⟩) / √2',
      gateSequence: 'X(q0) → H(q0) → CNOT(q0→q1) → CNOT(q1→q0) → CNOT(q0→q1)',
      steps: [
        'Steps 0–1 prepare test state |−⟩ = (|0⟩ − |1⟩)/√2 on q0 while leaving q1 in |0⟩.',
        'Step 2–3 entangle and partially transfer coherence between q0 and q1 via opposite-direction CNOTs.',
        'Step 4 completes uncomputation on q0, leaving q0 cleanly in |0⟩ (+Z) and q1 holding |−⟩ (−X).',
      ],
      expectedOutcome:
        'Amplitudes: |00⟩ = +0.707 (p = 0.50), |01⟩ = −0.707 (p = 0.50); Entangled = False; Bloch(q0) = (0, 0, +1), Bloch(q1) = (−1, 0, 0).',
      nextExperiment:
        'Use Step Simulation in Composer to inspect step 2 vs step 4: notice entanglement appears transiently mid-swap before canceling at completion.',
    },
  },
  {
    id: 'res-t-entangle',
    category: 'Sim',
    kind: 'Tutorial',
    title: 'Non-Clifford T-Gate Entanglement',
    summary: 'Combine Hadamard, π/8 T gate, and CNOT to inspect complex off-diagonal relative phase under entanglement.',
    meta: '2 qubits · Non-Clifford Phase',
    targetView: 'composer',
    starterId: 't-phase-entangle',
    tutorialDocs: {
      concept:
        'Clifford circuits (H, S, CNOT) alone can be simulated classically in polynomial time. Adding the non-Clifford T gate (a π/4 Z-rotation) unlocks universal fault-tolerant quantum computation and complex phase amplitudes.',
      formula: 'CNOT₀₁ (T ⊗ I)(H ⊗ I) |00⟩ = (|00⟩ + e^{iπ/4}|11⟩) / √2',
      gateSequence: 'step 0: H(q0)  →  step 1: T(q0)  →  step 2: CNOT(q0 → q1)',
      steps: [
        'H(q0) places q0 along the +X axis: (|0⟩ + |1⟩)/√2.',
        'T(q0) rotates the |1⟩ branch by +45° around Z to phase e^{iπ/4} = 0.707 + 0.707i.',
        'CNOT(q0 → q1) copies the bit correlation onto q1 while preserving the exact π/4 complex amplitude on |11⟩.',
      ],
      expectedOutcome:
        'Amplitudes: |00⟩ = 0.707 + 0i (p = 0.50), |11⟩ = 0.500 + 0.500i (p = 0.50); Entangled = True; single-qubit purity = 0.500.',
      nextExperiment:
        'Replace T(q0) with S(q0) or add a second T(q0) gate at step 1 to verify T² = S on the statevector phase.',
    },
  },
  {
    id: 'res-rotations',
    category: 'Opt',
    kind: 'Documentation',
    title: 'Parameterized Rotations (Rx, Ry, Rz)',
    summary: 'Tune continuous rotation angles in radians and watch live Bloch sphere axis-angle trajectories.',
    meta: 'Variational gates · Parameter inspector',
    targetView: 'composer',
    starterId: 'variational-layer',
  },
  {
    id: 'res-phase-interference',
    category: 'ML',
    kind: 'Tutorial',
    title: 'Phase & Interference (H → S → H)',
    summary: 'Trace single-qubit phase interference around the Bloch sphere and inspect pure-state coherence.',
    meta: '1 qubit · Interference & Phase',
    targetView: 'composer',
    starterId: 'superposition-phase',
    tutorialDocs: {
      concept:
        'Phase gates look invisible in the computational Z-basis until a second Hadamard interferes the |0⟩ and |1⟩ branches together. H·S·H turns a pure Z eigenstate into an imaginary Y eigenstate.',
      formula: 'H · S · H |0⟩ = (1 + i)/2 |0⟩ + (1 − i)/2 |1⟩   →   Bloch = (0, −1, 0)',
      gateSequence: 'step 0: H(q0)  →  step 1: S(q0)  →  step 2: H(q0)',
      steps: [
        'H(q0) maps |0⟩ (+Z) to |+⟩ (+X) with equal real amplitudes.',
        'S(q0) adds a +π/2 phase to |1⟩, rotating |+⟩ (+X) around Z to |+i⟩ (+Y).',
        'Final H(q0) interferes the complex phases, producing (0.5 + 0.5i)|0⟩ + (0.5 − 0.5i)|1⟩ at Bloch (0, −1, 0).',
      ],
      expectedOutcome:
        'Amplitudes: |0⟩ = 0.50 + 0.50i (p = 0.50), |1⟩ = 0.50 − 0.50i (p = 0.50); Entangled = False; purity = 1.000; Bloch = (0, −1, 0).',
      nextExperiment:
        'Ask the AI Inspector to compare H → S → H versus H → Z → H and verify the final probabilities in Composer.',
    },
  },
  {
    id: 'res-deutsch-jozsa',
    category: 'ML',
    kind: 'Tutorial',
    title: 'Deutsch–Jozsa Balanced Oracle',
    summary: 'Identify a balanced two-qubit Boolean oracle in one query using superposition and phase kickback.',
    meta: '2 qubits · Query Complexity Advantage',
    targetView: 'composer',
    starterId: 'deutsch-jozsa',
    tutorialDocs: {
      concept:
        'Deutsch’s algorithm evaluates whether f(x) is constant or balanced using just a single call to the oracle U_f. Preparing ancilla q1 in |−⟩ converts bit-flips into a phase kickback on query register q0.',
      formula: 'H₀ · CNOT₀₁ (|+⟩ ⊗ |−⟩) = |1⟩ ⊗ |−⟩ = (|10⟩ − |11⟩) / √2',
      gateSequence: 'X(q1) → H(q0), H(q1) → CNOT(q0 → q1) → H(q0)',
      steps: [
        'Prepare ancilla q1 in |1⟩ via X(q1), then apply H to both wires so state becomes |+⟩ ⊗ |−⟩.',
        'Apply the balanced oracle CNOT(q0 → q1): phase kickback flips q0 from |+⟩ to |−⟩.',
        'Apply final H(q0) to rotate query qubit q0 deterministically to |1⟩ (−Z pole), certifying a balanced oracle.',
      ],
      expectedOutcome:
        'Amplitudes: |10⟩ = +0.707 (p = 0.50), |11⟩ = −0.707 (p = 0.50); q0 = |1⟩ deterministically (Bloch (0, 0, −1)), q1 = |−⟩ (−1, 0, 0); Entangled = False.',
      nextExperiment:
        'Remove CNOT(q0 → q1) to model the constant oracle f(x) = 0 and verify query qubit q0 collapses to |0⟩ (+Z) instead.',
    },
  },
  {
    id: 'res-phase-kickback',
    category: 'ML',
    kind: 'Tutorial',
    title: 'CZ Phase Kickback & Interference',
    summary: 'Demonstrate symmetric controlled-Z phase kickback turning control q0 from |+⟩ to |1⟩.',
    meta: '2 qubits · Phase Kickback',
    targetView: 'composer',
    starterId: 'phase-kickback',
    tutorialDocs: {
      concept:
        'Controlled-Z applies a −1 phase exclusively to |11⟩. When the target qubit starts in |1⟩ and the control is in superposition |+⟩, CZ acts identically to Z on the control wire — the foundation of Grover and QPE.',
      formula: 'H₀ · CZ₀₁ · (H ⊗ X) |00⟩ = H₀ · (|−⟩ ⊗ |1⟩) = |11⟩',
      gateSequence: 'step 0: H(q0), X(q1)  →  step 1: CZ(q0 → q1)  →  step 2: H(q0)',
      steps: [
        'Step 0 prepares query qubit q0 in |+⟩ via H(q0) and flags target q1 in |1⟩ via X(q1).',
        'Step 1 applies CZ(q0 → q1), negating the |11⟩ amplitude and flipping q0 from |+⟩ to |−⟩.',
        'Step 2 applies H(q0), interfering amplitudes deterministically into |11⟩ with probability 1.0.',
      ],
      expectedOutcome:
        'Amplitude: |11⟩ = 1.000 + 0i (p = 1.00); Entangled = False; both Bloch vectors point to −Z (0, 0, −1) with purity 1.000.',
      nextExperiment:
        'Remove X(q1) so the target begins in |0⟩: verify CZ leaves q0 in |+⟩ and final H(q0) returns |00⟩.',
    },
  },
  {
    id: 'res-agent-guide',
    category: 'ML',
    kind: 'Documentation',
    title: 'Context-Aware AI Quantum Inspector',
    summary: 'Inspect circuits, trace tool-backed Qiskit telemetry, and review AI-proposed gate edits with version-checked Human-in-the-Loop approvals.',
    meta: 'LangGraph · 20 tools (11 inspection + 9 HITL edits)',
    targetView: 'composer',
    starterId: 'superposition-phase',
    apiDocs: {
      baseUrlNote:
        'Runs on server-isolated LangGraph orchestration with Pydantic tool schemas, SQLite checkpoint memory, rate limiting, and atomic HITL approval execution.',
      endpoints: [
        {
          method: 'POST',
          path: '/api/v1/agent/chat',
          summary: 'Send a natural-language prompt with circuit_id and optional selected_qubit / selected_gate_id context.',
        },
        {
          method: 'GET',
          path: '/api/v1/agent/executions/detail/{execution_id}',
          summary: 'Inspect full Source Trace Explorer steps, tool inputs/outputs, latency, and token metrics.',
        },
        {
          method: 'POST',
          path: '/api/v1/agent/approvals/{approval_id}/approve',
          summary: 'Verify circuit_version match and atomically commit an AI-proposed mutation.',
        },
        {
          method: 'POST',
          path: '/api/v1/agent/approvals/{approval_id}/reject',
          summary: 'Dismiss a staged AI proposal with zero side effects on circuit state.',
        },
        {
          method: 'WS',
          path: '/api/v1/agent/ws/{circuit_id}',
          summary: 'Stream real-time agent_activity and approval_resolved events.',
        },
      ],
      requestExample: {
        title: 'POST /api/v1/agent/chat',
        payload: `{
  "circuit_id": "c-...",
  "circuit_version": 3,
  "message": "Verify entanglement and inspect qubit q0 Bloch vector."
}`,
      },
      responseExample: {
        title: '200 OK · AgentChatResponse (truncated)',
        payload: `{
  "thread_id": "circuit_c-...",
  "circuit_id": "c-...",
  "circuit_version": 3,
  "execution_id": "exec-...",
  "tool_calls": [
    { "tool_name": "get_quantum_state", "status": "success", "duration_ms": 14 }
  ],
  "pending_approvals": [],
  "response": "Confirmed via Qiskit statevector: |Φ+⟩ is entangled with q0 purity 0.500."
}`,
      },
    },
  },
  {
    id: 'res-api-circuit',
    category: 'QIS',
    kind: 'API Reference',
    title: 'Circuit & Mutation REST API',
    summary: 'Version-checked CRUD operations, gate placement validation, and undo snapshots over FastAPI.',
    meta: '/api/v1/circuit · OpenAPI schema',
    targetView: 'learn',
    apiDocs: {
      baseUrlNote:
        'All mutation routes pass through CircuitMutationService and enforce optimistic version locking (409 VERSION_CONFLICT on stale circuit_version).',
      endpoints: [
        {
          method: 'POST',
          path: '/api/v1/circuit',
          summary: 'Create a circuit (name, num_qubits, optional project_id); returns 201 Circuit JSON.',
        },
        {
          method: 'POST',
          path: '/api/v1/circuit/{circuit_id}/gates',
          summary: 'Validate and place a gate using target_qubit_id, optional control_qubit_id, step, and parameters.',
        },
        {
          method: 'GET',
          path: '/api/v1/circuit/{circuit_id}/versions?limit=25&offset=0',
          summary: 'List paginated mutation history with per-version semantic diffs.',
        },
        {
          method: 'POST',
          path: '/api/v1/circuit/{circuit_id}/undo',
          summary: 'Revert the circuit non-destructively to the previous snapshot.',
        },
        {
          method: 'POST',
          path: '/api/v1/circuit/{circuit_id}/validate',
          summary: 'Run structural validation checks and return ValidationResult.',
        },
      ],
      requestExample: {
        title: 'POST /api/v1/circuit/{circuit_id}/gates',
        payload: `{
  "gate_type": "CNOT",
  "target_qubit_id": "q1",
  "control_qubit_id": "q0",
  "step": 1,
  "circuit_version": 2
}`,
      },
      responseExample: {
        title: '200 OK · Updated Circuit JSON',
        payload: `{
  "circuit_id": "c-...",
  "version": 3,
  "num_qubits": 2,
  "gates": [
    {
      "id": "g-...",
      "type": "CNOT",
      "controls": ["q0"],
      "targets": ["q1"],
      "step": 1,
      "validation_status": "valid"
    }
  ]
}`,
      },
    },
  },
  {
    id: 'res-api-sim',
    category: 'Sim',
    kind: 'API Reference',
    title: 'Statevector & Shots Endpoints',
    summary: 'Execute full-circuit simulations, step traces, and sampled measurements via /api/v1/simulation.',
    meta: '/api/v1/simulation · WebSocket events',
    targetView: 'workloads',
    apiDocs: {
      baseUrlNote:
        'Simulations run deterministically on Qiskit Statevector / Aer and persist runs plus WebSocket updates keyed by circuit_id.',
      endpoints: [
        {
          method: 'POST',
          path: '/api/v1/simulation/run',
          summary: 'Execute authoritative full statevector simulation (returns statevector, per_qubit Bloch & entanglement_info).',
        },
        {
          method: 'POST',
          path: '/api/v1/simulation/steps',
          summary: 'Compute intermediate SimulationResult snapshots after each circuit step.',
        },
        {
          method: 'POST',
          path: '/api/v1/simulation/measure',
          summary: 'Run sampled measurements (circuit_id, circuit_version, shots=1024) and return counts.',
        },
        {
          method: 'GET',
          path: '/api/v1/simulation/{circuit_id}/evidence',
          summary: 'Fetch combined statevector, measurement, staleness flags, and latest run status.',
        },
        {
          method: 'WS',
          path: '/api/v1/simulation/ws/{circuit_id}',
          summary: 'Stream real-time simulation_started, simulation_completed, circuit_updated, and agent_activity events.',
        },
      ],
      requestExample: {
        title: 'POST /api/v1/simulation/run',
        payload: `{
  "circuit_id": "c-...",
  "circuit_version": 3
}`,
      },
      responseExample: {
        title: '200 OK · MultiQubitSimResponse (truncated)',
        payload: `{
  "run_id": "run-...",
  "circuit_id": "c-...",
  "circuit_version": 3,
  "result": {
    "simulator_backend": "qiskit_statevector",
    "provenance": "exact_statevector",
    "entanglement_info": { "is_entangled": true },
    "statevector": [
      { "basis": "00", "amplitude_re": 0.7071, "amplitude_im": 0.0, "probability": 0.5 },
      { "basis": "11", "amplitude_re": 0.7071, "amplitude_im": 0.0, "probability": 0.5 }
    ]
  }
}`,
      },
    },
  },
]

export const RESEARCH_HIGHLIGHTS: ResearchHighlight[] = [
  {
    id: 'hl-1',
    category: 'QIS',
    title: 'Exact Reduced Density Matrices on Arbitrary Wire Subsets',
    summary: 'Partial-trace evaluation computes per-qubit Bloch coordinates (x, y, z) and purity directly from the Qiskit DensityMatrix.',
    meta: 'Qiskit Quantum Info · Deterministic Engine',
  },
  {
    id: 'hl-2',
    category: 'Sim',
    title: 'True Axis-Angle Bloch Trajectory Rendering',
    summary: 'Single-qubit rotations animate around canonical physical axes (e.g., 180° around (X+Z)/√2 for Hadamard) instead of shortest arcs.',
    meta: 'Three.js Visualizer · Phase-accurate kinematics',
  },
  {
    id: 'hl-3',
    category: 'ML',
    title: 'Tool-Grounded LangGraph Agent with HITL Safety & Source Trace',
    summary: 'Zero hallucinated amplitudes: 11 read-only Qiskit telemetry/simulation tools plus 9 version-checked mutation proposals gated by human approval.',
    meta: 'LangGraph · 20 Pydantic Tools · SQLite Checkpointing',
  },
]

export const GATE_REFERENCE_ROWS: {
  symbol: string
  name: string
  category: ResourceCategory
  matrixSummary: string
  effect: string
}[] = [
  { symbol: 'H', name: 'Hadamard', category: 'QIS', matrixSummary: '1/√2 [[1, 1], [1, -1]]', effect: 'Creates equal superposition |+⟩ from |0⟩ and |-⟩ from |1⟩' },
  { symbol: 'X', name: 'Pauli-X (NOT)', category: 'QIS', matrixSummary: '[[0, 1], [1, 0]]', effect: 'Bit flip (π rotation about the Bloch X axis)' },
  { symbol: 'Y', name: 'Pauli-Y', category: 'QIS', matrixSummary: '[[0, -i], [i, 0]]', effect: 'Bit + phase flip (π rotation about Y)' },
  { symbol: 'Z', name: 'Pauli-Z', category: 'QIS', matrixSummary: '[[1, 0], [0, -1]]', effect: 'Phase flip |1⟩ → -|1⟩ (π rotation about Z)' },
  { symbol: 'S / T', name: 'Phase Gates', category: 'QIS', matrixSummary: 'diag(1, i) / diag(1, e^{iπ/4})', effect: 'π/2 and π/4 Z-axis phase rotations' },
  { symbol: 'Rx / Ry / Rz', name: 'Parametric Rotations', category: 'Opt', matrixSummary: 'exp(-i θ σ / 2)', effect: 'Continuous θ rotations for variational circuits' },
  { symbol: 'CNOT / CZ', name: 'Controlled Entanglers', category: 'Sim', matrixSummary: '2-qubit conditional unitary', effect: 'Generates entanglement and conditional phase kickback' },
  { symbol: 'Measure', name: 'Computational Basis Readout', category: 'ML', matrixSummary: 'Projective |0⟩ / |1⟩', effect: 'Samples outcomes and aggregates counts over configured shots' },
]
