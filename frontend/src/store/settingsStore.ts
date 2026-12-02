// settingsStore — Phase 4 Zustand store for public settings and LLM connectivity checks.
// Strictly read-only for LLM provider configuration; never handles API keys.

import { create } from 'zustand'
import type { LLMHealthCheck, PublicSettings } from '../types/agent'
import * as agentApi from '../api/agentApi'

interface SettingsState {
  settings: PublicSettings | null
  healthCheck: LLMHealthCheck | null
  isLoadingSettings: boolean
  isCheckingHealth: boolean
  error: string | null

  fetchSettings: () => Promise<void>
  runHealthCheck: () => Promise<void>
}

export const useSettingsStore = create<SettingsState>((set) => ({
  settings: null,
  healthCheck: null,
  isLoadingSettings: false,
  isCheckingHealth: false,
  error: null,

  fetchSettings: async () => {
    set({ isLoadingSettings: true, error: null })
    try {
      const settings = await agentApi.getPublicSettings()
      set({ settings, isLoadingSettings: false })
    } catch (err) {
      set({
        isLoadingSettings: false,
        error: err instanceof Error ? err.message : 'Failed to load settings',
      })
    }
  },

  runHealthCheck: async () => {
    set({ isCheckingHealth: true, error: null })
    try {
      const healthCheck = await agentApi.checkLLMHealth()
      set({ healthCheck, isCheckingHealth: false })
    } catch (err) {
      set({
        isCheckingHealth: false,
        error: err instanceof Error ? err.message : 'Connectivity check failed',
      })
    }
  },
}))
