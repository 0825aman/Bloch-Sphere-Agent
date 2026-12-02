// Phase 5 Export & Reporting API client.

import { apiUrl } from './base'

const BASE = apiUrl('/api/v1/export')

export interface ExportPayload {
  format: string
  filename: string
  media_type: string
  content: string
  warnings: string[]
  is_valid?: boolean
  is_stale?: boolean
  circuit_version?: number
}

async function handleExportResponse(res: Response): Promise<ExportPayload> {
  if (!res.ok) {
    const body = (await res.json().catch(() => ({}))) as {
      detail?: { message?: string } | string
      message?: string
    }
    const msg =
      (typeof body.detail === 'object' ? body.detail?.message : body.detail) ??
      body.message ??
      `Export failed: HTTP ${res.status}`
    throw new Error(msg)
  }
  return res.json() as Promise<ExportPayload>
}

export async function exportCircuitArtifact(
  circuitId: string,
  format: 'openqasm2' | 'openqasm3' | 'json',
): Promise<ExportPayload> {
  const res = await fetch(`${BASE}/${circuitId}/circuit?format=${format}`, {
    credentials: 'include',
  })
  return handleExportResponse(res)
}

export async function exportSimulationArtifact(
  circuitId: string,
  format: 'json' | 'csv',
): Promise<ExportPayload> {
  const res = await fetch(`${BASE}/${circuitId}/simulation?format=${format}`, {
    credentials: 'include',
  })
  return handleExportResponse(res)
}

export async function exportExecutionReport(
  circuitId: string,
  format: 'markdown' | 'json',
): Promise<ExportPayload> {
  const res = await fetch(`${BASE}/${circuitId}/report?format=${format}`, {
    credentials: 'include',
  })
  return handleExportResponse(res)
}
