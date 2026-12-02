// Quantum simulation types — Phase 1 + Phase 3 + Phase 5

export type GateType =
  | 'X' | 'Y' | 'Z' | 'H'
  | 'S' | 'Sdg' | 'T' | 'Tdg' | 'SX' | 'SXdg'
  | 'RX' | 'RY' | 'RZ'

export interface GateParameter {
  theta?: number
  phi?: number
  lam?: number
}

export interface ComplexEntry {
  re: number
  im: number
}

export interface BlochVector {
  x: number
  y: number
  z: number
}

export interface ReducedQubitState {
  qubit_id: string
  bloch_vector: BlochVector
  is_mixed: boolean
  purity: number
  theta_deg: number
  phi_deg: number
  state_label: string
  density_matrix?: ComplexEntry[][] | null
}

export interface BasisStateAmplitude {
  basis: string
  amplitude_re: number
  amplitude_im: number
  probability: number
}

export interface EntanglementInfo {
  is_entangled: boolean
  entangled_pairs: [string, string][]
}

export interface SimulationResult {
  simulation_id: string
  circuit_id: string
  circuit_version: number
  num_qubits: number
  statevector: BasisStateAmplitude[]
  per_qubit: ReducedQubitState[]
  entanglement_info: EntanglementInfo
  density_matrix?: ComplexEntry[][] | null
  execution_step: number | null
  execution_time_ms?: number | null
  simulator_backend?: string
  provenance?: string
  is_stale: boolean
  simulated_at: string
}

export interface SingleQubitSimRequest {
  gate_type: GateType
  parameters: GateParameter
  initial_bloch_vector?: BlochVector
}

export interface SingleQubitSimResponse {
  bloch_vector: BlochVector
  theta_deg: number
  phi_deg: number
  state_label: string
  purity: number
  is_mixed: boolean
}

export interface MultiQubitSimRequest {
  circuit_id: string
  circuit_version?: number
}

export interface MultiQubitSimResponse {
  run_id: string
  simulation_id: string
  circuit_id: string
  circuit_version: number
  result: SimulationResult
}

export interface StepSimRequest {
  circuit_id: string
  circuit_version?: number
}

export interface StepSimResponse {
  run_id: string
  circuit_id: string
  circuit_version: number
  num_steps: number
  steps: SimulationResult[]
}

export interface MeasureRequest {
  circuit_id: string
  circuit_version?: number
  shots?: number
}

export interface MeasurementResult {
  run_id: string
  circuit_id: string
  circuit_version: number
  shots: number
  counts: Record<string, number>
  probabilities: Record<string, number>
  simulator_backend?: string
  provenance?: string
  simulated_at: string
}

export type ExecutionStatus = 'idle' | 'running' | 'completed' | 'failed'

export interface RunStatusResponse {
  run_id: string
  circuit_id: string
  circuit_version: number
  run_type?: string
  status: ExecutionStatus
  num_steps: number | null
  started_at: string
  completed_at: string | null
}

export interface SimulationEvidenceResponse {
  circuit_id: string
  circuit_version: number
  has_statevector: boolean
  has_measurement: boolean
  is_statevector_stale: boolean
  is_measurement_stale: boolean
  statevector_result: SimulationResult | null
  measurement_result: MeasurementResult | null
  provenance_summary: Record<string, string>
  latest_run: RunStatusResponse | null
}

export type WsEventType =
  | 'initial_state'
  | 'simulation_started'
  | 'simulation_completed'
  | 'simulation_failed'
  | 'step_result'
  | 'measurement_result'
  | 'circuit_updated'
  | 'agent_activity'
  | 'approval_requested'
  | 'approval_resolved'
  | 'agent_snapshot'

export interface WsEvent {
  type: WsEventType
  circuit_id: string
  payload?: unknown
  [key: string]: unknown
}
