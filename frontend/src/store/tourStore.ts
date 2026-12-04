import { create } from 'zustand'
import type { AuthUser } from '../types/auth'
import { useAuthStore } from './authStore'
import { useUIStore } from './uiStore'

export interface TourState {
  isActive: boolean
  stepIndex: number
  hasAutoStartedForUserId: string | null

  tryAutoStart: (user: AuthUser) => void
  start: () => void
  goTo: (index: number, totalSteps?: number) => void
  next: (totalSteps: number) => void
  back: () => void
  skip: () => void
  finish: () => void
  restart: () => void
  resetLocalSession: () => void
}

export const useTourStore = create<TourState>((set, get) => ({
  isActive: false,
  stepIndex: 0,
  hasAutoStartedForUserId: null,

  tryAutoStart: (user) => {
    if (!user || user.has_completed_onboarding) return
    const { hasAutoStartedForUserId, isActive } = get()
    if (hasAutoStartedForUserId === user.user_id || isActive) return
    set({
      hasAutoStartedForUserId: user.user_id,
      isActive: true,
      stepIndex: 0,
    })
  },

  start: () => {
    const uid = useAuthStore.getState().user?.user_id ?? get().hasAutoStartedForUserId
    set({
      hasAutoStartedForUserId: uid,
      isActive: true,
      stepIndex: 0,
    })
  },

  goTo: (index, totalSteps) => {
    const bounded =
      typeof totalSteps === 'number'
        ? Math.max(0, Math.min(index, totalSteps - 1))
        : Math.max(0, index)
    set({ stepIndex: bounded })
  },

  next: (totalSteps) => {
    const nextIdx = get().stepIndex + 1
    if (nextIdx >= totalSteps) {
      get().finish()
      return
    }
    set({ stepIndex: nextIdx })
  },

  back: () => {
    set((s) => ({ stepIndex: Math.max(0, s.stepIndex - 1) }))
  },

  skip: () => {
    const ui = useUIStore.getState()
    ui.setSettingsOpen(false)
    ui.setMobileMenuOpen(false)
    set({ isActive: false, stepIndex: 0 })
    useAuthStore.getState().completeOnboarding().catch(() => {})
  },

  finish: () => {
    const ui = useUIStore.getState()
    ui.setSettingsOpen(false)
    ui.setMobileMenuOpen(false)
    set({ isActive: false, stepIndex: 0 })
    useAuthStore.getState().completeOnboarding().catch(() => {})
  },

  restart: () => {
    const ui = useUIStore.getState()
    ui.setSettingsOpen(false)
    ui.setMobileMenuOpen(false)
    const uid = useAuthStore.getState().user?.user_id ?? get().hasAutoStartedForUserId
    set({
      hasAutoStartedForUserId: uid,
      isActive: true,
      stepIndex: 0,
    })
  },

  resetLocalSession: () => {
    set({ isActive: false, stepIndex: 0, hasAutoStartedForUserId: null })
  },
}))
