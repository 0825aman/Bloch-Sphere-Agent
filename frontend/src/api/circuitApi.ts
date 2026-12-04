// Circuit API client — all circuit mutation endpoints
// Matches the Phase 2 backend REST API

import type {
  Circuit,
  GateTypeName,
  PaginatedVersionsResponse,
  ValidationResult,
} from '../types/circuit'
import type { CircuitDiff } from '../types/agent'
import { apiUrl } from './base'

const BASE = apiUrl('/api/v1/circuit')

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const resp = await fetch(url, {
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    ...options,
  })
  if (!resp.ok) {
    const body = await resp.json().catch(() => ({}))
    const msg = body?.detail?.message ?? body?.detail ?? `HTTP ${resp.status}`
    throw new Error(msg)
  }
  return resp.json()
}

// ── Circuit lifecycle ─────────────────────────────────────────────────────────

export function createCircuit(name: string, numQubits: number, projectId?: string): Promise<Circuit> {
  return request<Circuit>(BASE, {
    method: 'POST',
    body: JSON.stringify({ name, num_qubits: numQubits, project_id: projectId }),
  })
}

export function getCircuit(circuitId: string): Promise<Circuit> {
  return request<Circuit>(`${BASE}/${circuitId}`)
}

export function renameCircuit(circuitId: string, name: string, circuitVersion?: number): Promise<Circuit> {
  return request<Circuit>(`${BASE}/${circuitId}`, {
    method: 'PATCH',
    body: JSON.stringify({ name, circuit_version: circuitVersion }),
  })
}

// ── Gate mutations ────────────────────────────────────────────────────────────

export interface AddGatePayload {
  gate_type: GateTypeName
  target_qubit_id: string
  step: number
  control_qubit_id?: string
  parameters?: { theta?: number; phi?: number; lam?: number }
  circuit_version?: number
}

export function addGate(circuitId: string, payload: AddGatePayload): Promise<Circuit> {
  return request<Circuit>(`${BASE}/${circuitId}/gates`, {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function removeGate(circuitId: string, gateId: string): Promise<Circuit> {
  return request<Circuit>(`${BASE}/${circuitId}/gates/${gateId}`, {
    method: 'DELETE',
  })
}

export interface ReplaceGatePayload {
  new_gate_type: GateTypeName
  circuit_version?: number
}

export function replaceGate(circuitId: string, gateId: string, payload: ReplaceGatePayload): Promise<Circuit> {
  return request<Circuit>(`${BASE}/${circuitId}/gates/${gateId}`, {
    method: 'PUT',
    body: JSON.stringify(payload),
  })
}

export interface UpdateGateParamsPayload {
  parameters: { theta?: number; phi?: number; lam?: number }
  circuit_version?: number
}

export function updateGateParams(circuitId: string, gateId: string, payload: UpdateGateParamsPayload): Promise<Circuit> {
  return request<Circuit>(`${BASE}/${circuitId}/gates/${gateId}/params`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  })
}

export interface MoveGatePayload {
  new_step: number
  new_target_qubit_id: string
  circuit_version?: number
}

export function moveGate(circuitId: string, gateId: string, payload: MoveGatePayload): Promise<Circuit> {
  return request<Circuit>(`${BASE}/${circuitId}/gates/${gateId}/position`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  })
}

// ── Qubit mutations ───────────────────────────────────────────────────────────

export interface AddQubitPayload {
  label?: string
  initial_state?: string
  circuit_version?: number
}

export function addQubit(circuitId: string, payload: AddQubitPayload): Promise<Circuit> {
  return request<Circuit>(`${BASE}/${circuitId}/qubits`, {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function removeQubit(circuitId: string, qubitId: string): Promise<Circuit> {
  return request<Circuit>(`${BASE}/${circuitId}/qubits/${qubitId}`, {
    method: 'DELETE',
  })
}

// ── History ───────────────────────────────────────────────────────────────────

export function undo(circuitId: string): Promise<Circuit> {
  return request<Circuit>(`${BASE}/${circuitId}/undo`, { method: 'POST' })
}

// ── Validation ────────────────────────────────────────────────────────────────

export function validateCircuit(circuitId: string): Promise<ValidationResult> {
  return request<ValidationResult>(`${BASE}/${circuitId}/validate`, { method: 'POST' })
}

// ── Phase 5: Version history, semantic compare & non-destructive restore ─────

export function getCircuitVersions(
  circuitId: string,
  limit = 25,
  offset = 0,
): Promise<PaginatedVersionsResponse> {
  return request<PaginatedVersionsResponse>(
    `${BASE}/${circuitId}/versions?limit=${limit}&offset=${offset}`,
  )
}

export function compareCircuitVersions(
  circuitId: string,
  fromVersion: number,
  toVersion: number,
): Promise<CircuitDiff> {
  return request<CircuitDiff>(
    `${BASE}/${circuitId}/compare?from_version=${fromVersion}&to_version=${toVersion}`,
  )
}

export function restoreCircuitVersion(
  circuitId: string,
  targetVersion: number,
  currentVersion?: number,
): Promise<Circuit> {
  const qs = currentVersion !== undefined ? `?circuit_version=${currentVersion}` : ''
  return request<Circuit>(`${BASE}/${circuitId}/restore/${targetVersion}${qs}`, {
    method: 'POST',
  })
}

export function deleteCircuit(
  circuitId: string,
): Promise<{ deleted: boolean; circuit_id: string }> {
  return request<{ deleted: boolean; circuit_id: string }>(`${BASE}/${circuitId}`, {
    method: 'DELETE',
  })
}

export function clearCircuitHistory(
  circuitId: string,
): Promise<{ deleted: boolean; circuit_id: string; deleted_count: number }> {
  return request<{ deleted: boolean; circuit_id: string; deleted_count: number }>(
    `${BASE}/${circuitId}/history`,
    { method: 'DELETE' },
  )
}

export function deleteCircuitHistoryEntry(
  circuitId: string,
  mutationId: string,
): Promise<{ deleted: boolean; circuit_id: string; mutation_id: string }> {
  return request<{ deleted: boolean; circuit_id: string; mutation_id: string }>(
    `${BASE}/${circuitId}/history/${mutationId}`,
    { method: 'DELETE' },
  )
}
