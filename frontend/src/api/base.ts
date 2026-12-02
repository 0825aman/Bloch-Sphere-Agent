/**
 * Environment-driven API & WebSocket base URL resolution — Phase 6.
 *
 * Defaults to same-origin relative URLs (`''`) for Vite dev proxy & Render
 * single-container hosting, while permitting an external API origin override
 * via `VITE_API_BASE_URL` for split static-site deployments.
 */

const RAW_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.trim() ?? ''
export const API_ORIGIN = RAW_BASE.replace(/\/+$/, '')

export function apiUrl(path: string): string {
  const normalized = path.startsWith('/') ? path : `/${path}`
  return `${API_ORIGIN}${normalized}`
}

export function wsUrl(path: string): string {
  const normalized = path.startsWith('/') ? path : `/${path}`
  if (API_ORIGIN) {
    const wsOrigin = API_ORIGIN.replace(/^http:/i, 'ws:').replace(/^https:/i, 'wss:')
    return `${wsOrigin}${normalized}`
  }
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  return `${protocol}//${window.location.host}${normalized}`
}
