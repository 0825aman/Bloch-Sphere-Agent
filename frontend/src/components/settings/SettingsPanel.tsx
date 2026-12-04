/**
 * SettingsPanel — Application preferences & server-side LLM configuration modal.
 *
 * Includes Appearance (Light / System / Dark) switching alongside interactive
 * session-scoped LLM provider/model switching (`PUT /api/v1/settings/llm`) and
 * live connectivity checks (`POST /api/v1/settings/llm/check`).
 * API keys are NEVER displayed, requested, or stored in the frontend.
 */

import { useEffect, useState } from 'react'
import { useSettingsStore } from '../../store/settingsStore'
import { useUIStore, type ThemeMode } from '../../store/uiStore'
import { resolveProviderOptions } from '../../utils/llmCatalog'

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
    isUpdatingLLM,
    error,
    fetchSettings,
    updateLLM,
    resetLLM,
    runHealthCheck,
  } = useSettingsStore()

  const themeMode = useUIStore((s) => s.themeMode)
  const setThemeMode = useUIStore((s) => s.setThemeMode)

  const [selectedProvider, setSelectedProvider] = useState('')
  const [selectedPreset, setSelectedPreset] = useState('')
  const [customModel, setCustomModel] = useState('')

  useEffect(() => {
    if (isOpen) {
      fetchSettings().catch(() => {})
    }
  }, [isOpen, fetchSettings])

  useEffect(() => {
    if (!settings) return
    const options = resolveProviderOptions(settings)
    const activeOpt = options.find((o) => o.provider === settings.llm_provider) ?? options[0]
    setSelectedProvider(settings.llm_provider)
    const isKnownPreset = activeOpt?.models.some((m) => m.id === settings.llm_model)
    if (isKnownPreset) {
      setSelectedPreset(settings.llm_model)
      setCustomModel('')
    } else {
      setSelectedPreset('__custom__')
      setCustomModel(settings.llm_model)
    }
  }, [settings])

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

  const providerOptions = settings ? resolveProviderOptions(settings) : []
  const currentOption =
    providerOptions.find((o) => o.provider === selectedProvider) ?? providerOptions[0]
  const effectiveModel =
    selectedPreset === '__custom__' ? customModel.trim() : selectedPreset.trim()
  const isDirty = Boolean(
    settings &&
      (selectedProvider !== settings.llm_provider ||
        (effectiveModel && effectiveModel !== settings.llm_model)),
  )
  const isOverridden = Boolean(
    settings &&
      settings.default_llm_provider &&
      (settings.llm_provider !== settings.default_llm_provider ||
        settings.llm_model !== settings.default_llm_model),
  )

  const handleSelectProvider = (provider: string) => {
    const opt = providerOptions.find((o) => o.provider === provider)
    if (!opt || !opt.configured) return
    setSelectedProvider(provider)
    if (settings && provider === settings.llm_provider) {
      const inList = opt.models.some((m) => m.id === settings.llm_model)
      setSelectedPreset(inList ? settings.llm_model : '__custom__')
      setCustomModel(inList ? '' : settings.llm_model)
    } else {
      setSelectedPreset(opt.default_model)
      setCustomModel('')
    }
  }

  const handleApplyLLM = () => {
    if (!selectedProvider || !effectiveModel) return
    updateLLM(selectedProvider, effectiveModel).catch(() => {})
  }

  return (
    <div
      className="fixed inset-0 z-50 bg-black/50 backdrop-blur-sm flex items-center justify-center p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="settings-modal-title"
      onClick={onClose}
    >
      <div
        className="bg-ql-surface border border-ql-border rounded w-full max-w-lg max-h-[90vh] flex flex-col overflow-hidden"
        style={{ boxShadow: 'var(--shadow-dialog)' }}
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex items-center justify-between px-4 py-3 border-b border-ql-border bg-ql-bg shrink-0">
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
        <div className="p-4 space-y-4 text-xs overflow-y-auto">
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
              {/* Interactive Provider & Model Switcher */}
              <div className="space-y-3 border-t border-ql-border pt-3">
                <div className="flex items-center justify-between gap-2">
                  <div className="text-[11px] font-semibold uppercase tracking-wider text-ql-text-muted">
                    AI Provider &amp; Model Switcher
                  </div>
                  <span className="text-[10px] font-mono text-ql-text-muted">
                    Session-scoped · Server keys
                  </span>
                </div>

                <div
                  className="grid grid-cols-1 sm:grid-cols-2 gap-2"
                  role="radiogroup"
                  aria-label="LLM provider selection"
                >
                  {providerOptions.map((opt) => {
                    const isSelected = selectedProvider === opt.provider
                    return (
                      <button
                        key={opt.provider}
                        type="button"
                        role="radio"
                        aria-checked={isSelected}
                        disabled={!opt.configured || isUpdatingLLM}
                        onClick={() => handleSelectProvider(opt.provider)}
                        title={
                          opt.configured
                            ? opt.description
                            : `${opt.label} requires server environment configuration`
                        }
                        className={`px-3 py-2 rounded border text-left transition-colors ${
                          isSelected
                            ? 'border-ql-accent bg-ql-accent/10'
                            : opt.configured
                              ? 'border-ql-border bg-ql-bg hover:border-ql-border-2'
                              : 'border-ql-border/50 bg-ql-bg/50 opacity-55 cursor-not-allowed'
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-semibold text-ql-text">{opt.label}</span>
                          <span
                            className={`text-[10px] font-mono px-1.5 py-0.5 rounded ${
                              opt.configured
                                ? 'bg-ql-green/15 text-ql-green'
                                : 'bg-ql-surface-2 text-ql-text-muted'
                            }`}
                          >
                            {opt.configured ? 'Ready' : 'No key'}
                          </span>
                        </div>
                        <div className="text-[10px] font-mono text-ql-text-muted truncate mt-1">
                          Default: {opt.default_model}
                        </div>
                      </button>
                    )
                  })}
                </div>

                {currentOption && (
                  <div className="space-y-2">
                    <label className="block space-y-1">
                      <span className="text-[11px] font-medium text-ql-text-muted">
                        Model ({currentOption.label})
                      </span>
                      <select
                        aria-label="LLM model"
                        value={selectedPreset}
                        disabled={isUpdatingLLM}
                        onChange={(e) => setSelectedPreset(e.target.value)}
                        className="w-full h-9 px-2.5 rounded bg-ql-bg border border-ql-border font-mono text-[11px] text-ql-text focus:outline-none focus:border-ql-accent"
                      >
                        {currentOption.models.map((m) => (
                          <option key={m.id} value={m.id}>
                            {m.label} ({m.id})
                          </option>
                        ))}
                        <option value="__custom__">Custom model ID…</option>
                      </select>
                    </label>

                    {selectedPreset === '__custom__' && (
                      <input
                        type="text"
                        aria-label="Custom model ID"
                        value={customModel}
                        onChange={(e) => setCustomModel(e.target.value)}
                        placeholder={`e.g. ${currentOption.default_model}`}
                        className="w-full h-9 px-2.5 rounded bg-ql-bg border border-ql-border font-mono text-[11px] text-ql-text placeholder:text-ql-text-muted focus:outline-none focus:border-ql-accent"
                      />
                    )}

                    <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                      <div className="flex items-center gap-2">
                        <button
                          type="button"
                          onClick={handleApplyLLM}
                          disabled={!isDirty || !effectiveModel || isUpdatingLLM}
                          className="nav-btn-primary text-xs"
                        >
                          {isUpdatingLLM ? 'Applying…' : 'Apply Model'}
                        </button>
                        {isOverridden && (
                          <button
                            type="button"
                            onClick={() => resetLLM().catch(() => {})}
                            disabled={isUpdatingLLM}
                            className="nav-btn text-xs"
                          >
                            Reset Default
                          </button>
                        )}
                      </div>
                      <button
                        type="button"
                        onClick={() =>
                          runHealthCheck(
                            selectedProvider || settings.llm_provider,
                            effectiveModel || settings.llm_model,
                          ).catch(() => {})
                        }
                        disabled={isCheckingHealth}
                        className="nav-btn text-xs"
                      >
                        {isCheckingHealth ? 'Checking…' : 'Check Connection'}
                      </button>
                    </div>
                  </div>
                )}

                <div className="bg-ql-bg border border-ql-border rounded p-3 space-y-1.5 font-mono text-[11px]">
                  <div className="flex justify-between gap-2">
                    <span className="text-ql-text-muted">Provider</span>
                    <span className="text-ql-accent font-semibold">{settings.llm_provider}</span>
                  </div>
                  <div className="flex justify-between gap-2">
                    <span className="text-ql-text-muted">Model</span>
                    <span className="text-ql-text truncate">{settings.llm_model}</span>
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

                <p className="text-[11px] text-ql-text-muted leading-relaxed">
                  Provider API keys are configured exclusively on the backend server via
                  environment variables and are never exposed or stored in the browser.
                </p>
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
        <div className="flex justify-end px-4 py-2.5 border-t border-ql-border bg-ql-bg shrink-0">
          <button type="button" onClick={onClose} className="nav-btn">
            Close
          </button>
        </div>
      </div>
    </div>
  )
}
