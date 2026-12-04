/**
 * Simulation API client — Phase 1 + Phase 3 + Phase 5.
 * Calls the backend FastAPI simulation endpoints with session credentials.
 */

import type {
  SingleQubitSimRequest,
  SingleQubitSimResponse,
  MultiQubitSimRequest,
  MultiQubitSimResponse,
  SimulationResult,
  SimulationEvidenceResponse,
  StepSimRequest,
  StepSimResponse,
  MeasureRequest,
  MeasurementResult,
  RunStatusResponse,
} from '../types/simulation'
import { apiUrl } from './base'

const BASE = apiUrl('/api/v1')

export async function simulateSingleQubit(
  request: SingleQubitSimRequest,
): Promise<SingleQubitSimResponse> {
  const response = await fetch(`${BASE}/simulation/single-qubit`, {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(request),
  })

  if (!response.ok) {
    const body = await response.json().catch(() => ({}))
    throw new Error(
      (body as { message?: string }).message ??
        `Simulation failed: HTTP ${response.status}`,
    )
  }

  return response.json() as Promise<SingleQubitSimResponse>
}

async function handleError(res: Response): Promise<never> {
  const body = (await res.json().catch(() => ({}))) as {
    detail?: { message?: string } | string
    message?: string
    error?: string
  }
  const detailMsg = typeof body.detail === 'object' ? body.detail?.message : body.detail
  throw new Error(detailMsg ?? body.message ?? body.error ?? `HTTP ${res.status}`)
}

export async function runSimulation(
  request: MultiQubitSimRequest,
): Promise<MultiQubitSimResponse> {
  const res = await fetch(`${BASE}/simulation/run`, {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(request),
  })
  if (!res.ok) return handleError(res)
  return res.json() as Promise<MultiQubitSimResponse>
}

export async function getLatestSimulation(
  circuitId: string,
): Promise<SimulationResult> {
  const res = await fetch(`${BASE}/simulation/${circuitId}/latest`, {
    credentials: 'include',
  })
  if (!res.ok) return handleError(res)
  return res.json() as Promise<SimulationResult>
}

export async function getSimulationEvidence(
  circuitId: string,
): Promise<SimulationEvidenceResponse> {
  const res = await fetch(`${BASE}/simulation/${circuitId}/evidence`, {
    credentials: 'include',
  })
  if (!res.ok) return handleError(res)
  return res.json() as Promise<SimulationEvidenceResponse>
}

export async function getSimulationStatus(
  circuitId: string,
): Promise<RunStatusResponse> {
  const res = await fetch(`${BASE}/simulation/${circuitId}/status`, {
    credentials: 'include',
  })
  if (!res.ok) return handleError(res)
  return res.json() as Promise<RunStatusResponse>
}

export async function runStepSimulation(
  request: StepSimRequest,
): Promise<StepSimResponse> {
  const res = await fetch(`${BASE}/simulation/steps`, {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(request),
  })
  if (!res.ok) return handleError(res)
  return res.json() as Promise<StepSimResponse>
}

export async function getStepResults(runId: string): Promise<StepSimResponse> {
  const res = await fetch(`${BASE}/simulation/steps/${runId}`, {
    credentials: 'include',
  })
  if (!res.ok) return handleError(res)
  return res.json() as Promise<StepSimResponse>
}

export async function runMeasurement(
  request: MeasureRequest,
): Promise<MeasurementResult> {
  const res = await fetch(`${BASE}/simulation/measure`, {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(request),
  })
  if (!res.ok) return handleError(res)
  return res.json() as Promise<MeasurementResult>
}

export async function listSimulationRuns(circuitId: string): Promise<RunStatusResponse[]> {
  const res = await fetch(`${BASE}/simulation/${circuitId}/runs`, {
    credentials: 'include',
  })
  if (!res.ok) return handleError(res)
  return res.json() as Promise<RunStatusResponse[]>
}

export async function deleteSimulationData(
  circuitId: string,
): Promise<{ deleted: boolean; circuit_id: string; deleted_results: number; deleted_runs: number }> {
  const res = await fetch(`${BASE}/simulation/${circuitId}`, {
    method: 'DELETE',
    credentials: 'include',
  })
  if (!res.ok) return handleError(res)
  return res.json() as Promise<{
    deleted: boolean
    circuit_id: string
    deleted_results: number
    deleted_runs: number
  }>
}

export async function deleteSimulationRun(
  runId: string,
): Promise<{ deleted: boolean; run_id: string; circuit_id: string }> {
  const res = await fetch(`${BASE}/simulation/run/${runId}`, {
    method: 'DELETE',
    credentials: 'include',
  })
  if (!res.ok) return handleError(res)
  return res.json() as Promise<{ deleted: boolean; run_id: string; circuit_id: string }>
}
