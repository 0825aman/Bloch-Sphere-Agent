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

export interface LearningResource {
  id: string
  category: ResourceCategory
  kind: 'Tutorial' | 'Documentation' | 'API Reference' | 'Research'
  title: string
  summary: string
  meta: string
  targetView: 'composer' | 'learn' | 'workloads'
  starterId?: string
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
      'Query QubitLab’s read-only LangGraph AI assistant backed by live Qiskit statevector telemetry—zero hallucinated amplitudes or probabilities.',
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
    id: 'res-agent-guide',
    category: 'ML',
    kind: 'Documentation',
    title: 'Context-Aware AI Quantum Inspector',
    summary: 'Ask natural-language questions backed by deterministic Qiskit tools and server-managed LLM routing.',
    meta: 'Read-only LangGraph · 10 inspection tools',
    targetView: 'composer',
    starterId: 'superposition-phase',
  },
  {
    id: 'res-api-circuit',
    category: 'QIS',
    kind: 'API Reference',
    title: 'Circuit & Mutation REST API',
    summary: 'Version-checked CRUD operations, gate placement validation, and undo snapshots over FastAPI.',
    meta: '/api/v1/circuit · OpenAPI schema',
    targetView: 'learn',
  },
  {
    id: 'res-api-sim',
    category: 'Sim',
    kind: 'API Reference',
    title: 'Statevector & Shots Endpoints',
    summary: 'Execute full-circuit simulations, step traces, and sampled measurements via /api/v1/simulation.',
    meta: '/api/v1/simulation · WebSocket events',
    targetView: 'workloads',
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
    title: 'Zero-Hallucination Quantum Tool Grounding',
    summary: 'The AI assistant never estimates probabilities inline; every quantitative value is sourced from live Qiskit simulation outputs.',
    meta: 'LangGraph 1.2 · Hybrid 3-layer SQLite memory',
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
