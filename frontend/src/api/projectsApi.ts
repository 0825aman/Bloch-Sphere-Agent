import type {
  CircuitSummaryItem,
  ProjectConversationItem,
  ProjectDetail,
  ProjectItem,
} from '../types/project'
import { apiUrl } from './base'

const BASE = apiUrl('/api/v1/projects')

async function req<T>(url: string, options?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    ...options,
  })
  if (!res.ok) {
    const body = (await res.json().catch(() => ({}))) as {
      detail?: { message?: string } | string
      message?: string
      error?: string
    }
    const msg =
      (typeof body?.detail === 'object' ? body.detail?.message : body?.detail) ??
      body?.message ??
      body?.error ??
      `HTTP ${res.status}`
    throw new Error(msg)
  }
  return res.json() as Promise<T>
}

export function listProjects(): Promise<ProjectItem[]> {
  return req<ProjectItem[]>(BASE)
}

export function createProject(name: string, description?: string): Promise<ProjectItem> {
  return req<ProjectItem>(BASE, {
    method: 'POST',
    body: JSON.stringify({ name, description }),
  })
}

export function getProjectDetail(projectId: string): Promise<ProjectDetail> {
  return req<ProjectDetail>(`${BASE}/${projectId}`)
}

export function updateProject(
  projectId: string,
  payload: { name?: string; description?: string },
): Promise<ProjectItem> {
  return req<ProjectItem>(`${BASE}/${projectId}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  })
}

export function deleteProject(
  projectId: string,
): Promise<{ deleted: boolean; project_id: string }> {
  return req<{ deleted: boolean; project_id: string }>(`${BASE}/${projectId}`, {
    method: 'DELETE',
  })
}

export function listProjectCircuits(projectId: string): Promise<CircuitSummaryItem[]> {
  return req<CircuitSummaryItem[]>(`${BASE}/${projectId}/circuits`)
}

export function listProjectConversations(
  projectId: string,
  limit = 100,
): Promise<ProjectConversationItem[]> {
  return req<ProjectConversationItem[]>(`${BASE}/${projectId}/conversations?limit=${limit}`)
}
