// Circuit data types — matches Pydantic Circuit model on backend

export type InitialState = '|0>' | '|1>' | '|+>' | '|->'

export interface Qubit {
  id: string
  index: number
  label: string
  initial_state: InitialState
}

export type GateTypeName =
  | 'H' | 'X' | 'Y' | 'Z'
  | 'S' | 'Sdg' | 'T' | 'Tdg' | 'SX' | 'SXdg'
  | 'RX' | 'RY' | 'RZ'
  | 'CNOT' | 'CZ' | 'SWAP' | 'CCX' | 'Measure'
  | 'I' | 'Barrier'

export type ValidationStatus = 'valid' | 'warning' | 'error'

export interface GatePosition {
  column: number
  row: number
}

export interface Gate {
  id: string
  type: GateTypeName
  targets: string[]
  controls: string[]
  parameters: { theta?: number; phi?: number; lam?: number }
  step: number
  position: GatePosition
  validation_status: ValidationStatus
  validation_message: string
}

export interface Measurement {
  id: string
  qubit_id: string
  classical_bit: number
  step: number
}

export interface CircuitMetadata {
  author: string
  tags: string[]
  description: string
}

export interface Circuit {
  circuit_id: string
  project_id: string
  name: string
  version: number
  created_at: string
  updated_at: string
  num_qubits: number
  qubits: Qubit[]
  gates: Gate[]
  measurements: Measurement[]
  metadata: CircuitMetadata
}

export interface Project {
  project_id: string
  name: string
  created_at: string
  updated_at: string
}

// ── Validation types (Phase 2) ──────────────────────────────────────────────

export type ValidationSeverity = 'error' | 'warning'

export interface ValidationIssue {
  code: string
  severity: ValidationSeverity
  gate_ids: string[]
  qubit_ids: string[]
  message: string
  suggestion?: string
}

export interface ValidationResult {
  is_valid: boolean
  errors: ValidationIssue[]
  warnings: ValidationIssue[]
}

export interface HistoryEntry {
  mutation_id: string
  from_version: number
  to_version: number
  action: string
  actor: string
  summary: string | null
  created_at: string
}

export interface VersionHistoryItem extends HistoryEntry {
  diff_summary?: string | null
  added_gates_count: number
  removed_gates_count: number
  modified_gates_count: number
}

export interface PaginatedVersionsResponse {
  circuit_id: string
  current_version: number
  total: number
  limit: number
  offset: number
  available_versions: number[]
  items: VersionHistoryItem[]
}
