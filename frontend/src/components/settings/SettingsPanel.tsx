/**
 * SettingsPanel — Application preferences & Phase 4 server-side LLM configuration modal.
 *
 * Includes Appearance (Light / System / Dark) switching alongside read-only LLM
 * provider info and live connectivity checks (`POST /api/v1/settings/llm/check`).
 * API keys are NEVER displayed, requested, or stored in the frontend.
 */

import { useEffect } from 'react'
import { useSettingsStore } from '../../store/settingsStore'
import { useUIStore, type ThemeMode } from '../../store/uiStore'

interface Props {
  isOpen: boolean
  onClose: () => void
}

const THEME_OPTIONS: { mode: ThemeMode; label: string; description: string }[] = [
  { mode: 'light', label: 'Light', description: 'Crisp enterprise daylight surface' },
  { mode: 'system', label: 'System', description: 'Follow OS appearance setting' },
  { mode: 'dark', label: 'Dark', description: 'Low-glare Carbon dark workspace' },
]

export default function SettingsPanel({ isOpen, onClose }: Props) {
  const {
    settings,
    healthCheck,
    isLoadingSettings,
    isCheckingHealth,
    error,
    fetchSettings,
    runHealthCheck,
  } = useSettingsStore()

  const themeMode = useUIStore((s) => s.themeMode)
  const setThemeMode = useUIStore((s) => s.setThemeMode)

  useEffect(() => {
    if (isOpen) {
      fetchSettings().catch(() => {})
    }
  }, [isOpen, fetchSettings])

  // Close dialog on Escape key (design.md §9)
  useEffect(() => {
    if (!isOpen) return
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [isOpen, onClose])

  if (!isOpen) return null

  return (
    <div
      className="fixed inset-0 z-50 bg-black/50 backdrop-blur-sm flex items-center justify-center p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="settings-modal-title"
      onClick={onClose}
    >
      <div
        className="bg-ql-surface border border-ql-border rounded w-full max-w-md overflow-hidden"
        style={{ boxShadow: 'var(--shadow-dialog)' }}
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex items-center justify-between px-4 py-3 border-b border-ql-border bg-ql-bg">
          <h2 id="settings-modal-title" className="text-sm font-semibold text-ql-text">
            QubitLab Settings
          </h2>
          <button
            type="button"
            onClick={onClose}
            className="text-ql-text-muted hover:text-ql-text text-sm px-1.5 py-0.5 rounded"
            aria-label="Close settings"
          >
            ✕
          </button>
        </div>

        {/* Body */}
        <div className="p-4 space-y-4 text-xs">
          {/* Appearance / Theme Selection (design.md §§8, 9) */}
          <div className="space-y-2">
            <div className="text-[11px] font-semibold uppercase tracking-wider text-ql-text-muted">
              Appearance
            </div>
            <div className="grid grid-cols-3 gap-2" role="radiogroup" aria-label="Theme selection">
              {THEME_OPTIONS.map((opt) => {
                const selected = themeMode === opt.mode
                return (
                  <button
                    key={opt.mode}
                    type="button"
                    role="radio"
                    aria-checked={selected}
                    onClick={() => setThemeMode(opt.mode)}
                    title={opt.description}
                    className={`px-3 py-2 rounded border text-left transition-colors ${
                      selected
                        ? 'border-ql-accent bg-ql-accent/10 text-ql-accent font-semibold'
                        : 'border-ql-border bg-ql-bg text-ql-text hover:border-ql-border-2'
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <span>{opt.label}</span>
                      {selected && <span aria-hidden="true">✓</span>}
                    </div>
                  </button>
                )
              })}
            </div>
          </div>

          {isLoadingSettings && !settings ? (
            <div className="text-ql-text-muted py-4 text-center">Loading settings…</div>
          ) : settings ? (
            <>
              {/* LLM Configuration (Read-only) */}
              <div className="space-y-2 border-t border-ql-border pt-3">
                <div className="text-[11px] font-semibold uppercase tracking-wider text-ql-text-muted">
                  AI Assistant Backend (Server-Managed)
                </div>
                <div className="bg-ql-bg border border-ql-border rounded p-3 space-y-2 font-mono text-[11px]">
                  <div className="flex justify-between">
                    <span className="text-ql-text-muted">Provider</span>
                    <span className="text-ql-accent font-semibold">{settings.llm_provider}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-ql-text-muted">Model</span>
                    <span className="text-ql-text">{settings.llm_model}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-ql-text-muted">Agent Status</span>
                    <span className={settings.agent_enabled ? 'text-ql-green' : 'text-ql-red'}>
                      {settings.agent_enabled ? 'Enabled' : 'Disabled'}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-ql-text-muted">Rate Limits</span>
                    <span className="text-ql-text">
                      {settings.max_requests_per_user_per_hour}/hr · {settings.max_requests_per_day_global}/day
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-ql-text-muted">Auto-Simulate</span>
                    <span className="text-ql-text">
                      ≤ {settings.auto_simulate_threshold} qubits
                    </span>
                  </div>
                </div>
                <p className="text-[11px] text-ql-text-muted leading-relaxed">
                  LLM provider credentials are managed exclusively on the backend server via
                  environment variables and are never shown or stored in the browser.
                </p>
              </div>

              {/* Connectivity Check */}
              <div className="space-y-2 border-t border-ql-border pt-3">
                <div className="flex items-center justify-between">
                  <span className="text-[11px] font-semibold uppercase tracking-wider text-ql-text-muted">
                    Provider Connectivity
                  </span>
                  <button
                    type="button"
                    onClick={() => runHealthCheck().catch(() => {})}
                    disabled={isCheckingHealth}
                    className="nav-btn-primary text-xs"
                  >
                    {isCheckingHealth ? 'Checking…' : 'Check Connection'}
                  </button>
                </div>

                {healthCheck && (
                  <div
                    className={`rounded border p-2.5 space-y-1 text-[11px] ${
                      healthCheck.reachable
                        ? 'bg-ql-green/10 border-ql-green/40 text-ql-text'
                        : 'bg-ql-red/10 border-ql-red/40 text-ql-text'
                    }`}
                  >
                    <div className="flex items-center justify-between font-mono">
                      <span className={healthCheck.reachable ? 'text-ql-green font-semibold' : 'text-ql-red font-semibold'}>
                        {healthCheck.reachable ? '● Reachable' : '○ Unreachable'} ({healthCheck.provider})
                      </span>
                      <span className="text-ql-text-muted">{healthCheck.latency_ms} ms</span>
                    </div>
                    <div className="text-ql-text-muted break-words">{healthCheck.message}</div>
                  </div>
                )}
              </div>
            </>
          ) : null}

          {error && (
            <div className="text-[11px] text-ql-red bg-ql-red/10 border border-ql-red/30 rounded px-3 py-2">
              {error}
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="flex justify-end px-4 py-2.5 border-t border-ql-border bg-ql-bg">
          <button type="button" onClick={onClose} className="nav-btn">
            Close
          </button>
        </div>
      </div>
    </div>
  )
}
