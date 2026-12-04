import { create } from 'zustand'
import * as agentApi from '../api/agentApi'
import * as circuitApi from '../api/circuitApi'
import * as projectsApi from '../api/projectsApi'
import * as simApi from '../api/simulationApi'
import type { ProjectDetail, ProjectItem } from '../types/project'
import { useAgentStore } from './agentStore'
import { useCircuitStore } from './circuitStore'
import { useMultiSimStore } from './multiSimStore'
import { useUIStore } from './uiStore'

function projectStorageKey(userId: string | null): string {
  return `qubitlab.activeProject.${userId ?? 'anon'}`
}

function clearWorkspaceCircuitState(): void {
  useMultiSimStore.getState().clearResults()
  useAgentStore.getState().reset()
  useCircuitStore.getState().clearCircuit()
  useUIStore.getState().setActiveCircuit(null)
}

interface ProjectState {
  projects: ProjectItem[]
  activeProjectId: string | null
  activeProjectDetail: ProjectDetail | null
  isLoadingProjects: boolean
  isLoadingDetail: boolean
  isMutating: boolean
  error: string | null

  fetchProjects: (userId: string, options?: { autoSelect?: boolean }) => Promise<ProjectItem[]>
  refreshActiveProject: () => Promise<void>
  selectProject: (
    projectId: string,
    userId?: string | null,
    options?: { circuitId?: string; openComposer?: boolean },
  ) => Promise<void>
  createProject: (
    name: string,
    description: string | undefined,
    userId: string,
    initialCircuit?: { name: string; numQubits: number } | null,
    openComposer?: boolean,
  ) => Promise<ProjectItem>
  renameProject: (projectId: string, name: string, description?: string) => Promise<void>
  deleteProject: (projectId: string, userId: string) => Promise<void>
  createCircuitInProject: (
    projectId: string,
    name: string,
    numQubits: number,
    openComposer?: boolean,
  ) => Promise<string>
  openCircuitInProject: (projectId: string, circuitId: string, userId?: string | null) => Promise<void>
  deleteCircuitInProject: (circuitId: string) => Promise<void>
  deleteSimulationDataInProject: (circuitId: string) => Promise<void>
  deleteSimulationRunInProject: (circuitId: string, runId: string) => Promise<void>
  clearCircuitChatInProject: (circuitId: string) => Promise<void>
  clearError: () => void
  resetAll: () => void
}

export const useProjectStore = create<ProjectState>((set, get) => ({
  projects: [],
  activeProjectId: null,
  activeProjectDetail: null,
  isLoadingProjects: false,
  isLoadingDetail: false,
  isMutating: false,
  error: null,

  fetchProjects: async (userId, options) => {
    const autoSelect = options?.autoSelect ?? true
    set({ isLoadingProjects: true, error: null })
    try {
      const list = await projectsApi.listProjects()
      set({ projects: list, isLoadingProjects: false })

      if (!autoSelect) return list

      if (list.length === 0) {
        clearWorkspaceCircuitState()
        set({ activeProjectId: null, activeProjectDetail: null })
        useUIStore.getState().setActiveView('projects')
        return list
      }

      let storedId: string | null = null
      try {
        storedId =
          typeof window !== 'undefined'
            ? window.localStorage.getItem(projectStorageKey(userId))
            : null
      } catch {
        // ignore storage errors
      }
      const currentId = get().activeProjectId
      const target =
        list.find((p) => p.project_id === currentId) ??
        list.find((p) => p.project_id === storedId) ??
        list[0]

      if (target) {
        const activeCircuit = useCircuitStore.getState().circuit
        const preserveCircuitId =
          activeCircuit && activeCircuit.project_id === target.project_id
            ? activeCircuit.circuit_id
            : undefined
        await get().selectProject(target.project_id, userId, {
          circuitId: preserveCircuitId,
        })
      }
      return list
    } catch (err) {
      set({
        isLoadingProjects: false,
        error: err instanceof Error ? err.message : 'Unable to load projects.',
      })
      return []
    }
  },

  refreshActiveProject: async () => {
    const pid = get().activeProjectId
    if (!pid) return
    set({ isLoadingDetail: true })
    try {
      const [list, detail] = await Promise.all([
        projectsApi.listProjects(),
        projectsApi.getProjectDetail(pid),
      ])
      set({ projects: list, activeProjectDetail: detail, isLoadingDetail: false })
    } catch {
      set({ isLoadingDetail: false })
    }
  },

  selectProject: async (projectId, userId = null, options) => {
    const prevProjectId = get().activeProjectId
    if (prevProjectId !== projectId) {
      clearWorkspaceCircuitState()
    }
    try {
      if (typeof window !== 'undefined' && userId) {
        window.localStorage.setItem(projectStorageKey(userId), projectId)
      }
    } catch {
      // ignore storage errors
    }

    set({ activeProjectId: projectId, isLoadingDetail: true, error: null })
    try {
      const detail = await projectsApi.getProjectDetail(projectId)
      set({ activeProjectDetail: detail, isLoadingDetail: false })

      const targetCircuitId =
        options?.circuitId && detail.circuits.some((c) => c.circuit_id === options.circuitId)
          ? options.circuitId
          : detail.circuits[0]?.circuit_id ?? null

      if (targetCircuitId) {
        const loaded = useCircuitStore.getState().circuit
        if (!loaded || loaded.circuit_id !== targetCircuitId) {
          useMultiSimStore.getState().clearResults()
          useAgentStore.getState().reset()
          await useCircuitStore.getState().loadCircuit(targetCircuitId)
          useUIStore.getState().setActiveCircuit(targetCircuitId)
        }
      } else {
        clearWorkspaceCircuitState()
      }

      if (options?.openComposer) {
        useUIStore.getState().setActiveView('composer')
      }
    } catch (err) {
      set({
        isLoadingDetail: false,
        error: err instanceof Error ? err.message : 'Failed to open project.',
      })
    }
  },

  createProject: async (name, description, userId, initialCircuit, openComposer = false) => {
    set({ isMutating: true, error: null })
    try {
      const created = await projectsApi.createProject(name.trim(), description?.trim() || undefined)
      let firstCircuitId: string | undefined
      if (initialCircuit && initialCircuit.name.trim()) {
        const circ = await circuitApi.createCircuit(
          initialCircuit.name.trim(),
          initialCircuit.numQubits,
          created.project_id,
        )
        firstCircuitId = circ.circuit_id
      }
      const list = await projectsApi.listProjects()
      set({ projects: list, isMutating: false })
      await get().selectProject(created.project_id, userId, {
        circuitId: firstCircuitId,
        openComposer,
      })
      return created
    } catch (err) {
      set({
        isMutating: false,
        error: err instanceof Error ? err.message : 'Unable to create project.',
      })
      throw err
    }
  },

  renameProject: async (projectId, name, description) => {
    set({ isMutating: true, error: null })
    try {
      await projectsApi.updateProject(projectId, { name: name.trim(), description })
      const list = await projectsApi.listProjects()
      const activeId = get().activeProjectId
      const detail =
        activeId === projectId ? await projectsApi.getProjectDetail(projectId) : get().activeProjectDetail
      set({ projects: list, activeProjectDetail: detail, isMutating: false })
    } catch (err) {
      set({
        isMutating: false,
        error: err instanceof Error ? err.message : 'Failed to update project.',
      })
      throw err
    }
  },

  deleteProject: async (projectId, userId) => {
    set({ isMutating: true, error: null })
    try {
      await projectsApi.deleteProject(projectId)
      const list = await projectsApi.listProjects()
      const wasActive = get().activeProjectId === projectId
      set({ projects: list, isMutating: false })

      if (wasActive) {
        clearWorkspaceCircuitState()
        set({ activeProjectId: null, activeProjectDetail: null })
        if (list.length > 0) {
          await get().selectProject(list[0].project_id, userId)
        } else {
          try {
            if (typeof window !== 'undefined') {
              window.localStorage.removeItem(projectStorageKey(userId))
            }
          } catch {
            // ignore
          }
        }
      }
    } catch (err) {
      set({
        isMutating: false,
        error: err instanceof Error ? err.message : 'Failed to delete project.',
      })
      throw err
    }
  },

  createCircuitInProject: async (projectId, name, numQubits, openComposer = true) => {
    set({ isMutating: true, error: null })
    try {
      clearWorkspaceCircuitState()
      const created = await circuitApi.createCircuit(name.trim(), numQubits, projectId)
      useCircuitStore.getState().setCircuit(created)
      useUIStore.getState().setActiveCircuit(created.circuit_id)
      const [list, detail] = await Promise.all([
        projectsApi.listProjects(),
        projectsApi.getProjectDetail(projectId),
      ])
      set({
        projects: list,
        activeProjectId: projectId,
        activeProjectDetail: detail,
        isMutating: false,
      })
      if (openComposer) {
        useUIStore.getState().setActiveView('composer')
      }
      return created.circuit_id
    } catch (err) {
      set({
        isMutating: false,
        error: err instanceof Error ? err.message : 'Failed to create circuit.',
      })
      throw err
    }
  },

  openCircuitInProject: async (projectId, circuitId, userId = null) => {
    await get().selectProject(projectId, userId, {
      circuitId,
      openComposer: true,
    })
  },

  deleteCircuitInProject: async (circuitId) => {
    const pid = get().activeProjectId
    set({ isMutating: true, error: null })
    try {
      await circuitApi.deleteCircuit(circuitId)
      const current = useCircuitStore.getState().circuit
      const deletedActive = current?.circuit_id === circuitId
      if (deletedActive) {
        clearWorkspaceCircuitState()
      }
      if (pid) {
        const [list, detail] = await Promise.all([
          projectsApi.listProjects(),
          projectsApi.getProjectDetail(pid),
        ])
        set({ projects: list, activeProjectDetail: detail, isMutating: false })
        if (deletedActive && detail.circuits.length > 0) {
          const nextCid = detail.circuits[0].circuit_id
          await useCircuitStore.getState().loadCircuit(nextCid)
          useUIStore.getState().setActiveCircuit(nextCid)
        }
      } else {
        set({ isMutating: false })
      }
    } catch (err) {
      set({
        isMutating: false,
        error: err instanceof Error ? err.message : 'Failed to delete circuit.',
      })
      throw err
    }
  },

  deleteSimulationDataInProject: async (circuitId) => {
    const pid = get().activeProjectId
    set({ isMutating: true, error: null })
    try {
      await simApi.deleteSimulationData(circuitId)
      if (useCircuitStore.getState().circuit?.circuit_id === circuitId) {
        useMultiSimStore.getState().clearResults()
      }
      if (pid) {
        const [list, detail] = await Promise.all([
          projectsApi.listProjects(),
          projectsApi.getProjectDetail(pid),
        ])
        set({ projects: list, activeProjectDetail: detail, isMutating: false })
      } else {
        set({ isMutating: false })
      }
    } catch (err) {
      set({
        isMutating: false,
        error: err instanceof Error ? err.message : 'Failed to delete simulation data.',
      })
      throw err
    }
  },

  deleteSimulationRunInProject: async (circuitId, runId) => {
    const pid = get().activeProjectId
    set({ isMutating: true, error: null })
    try {
      await simApi.deleteSimulationRun(runId)
      if (useCircuitStore.getState().circuit?.circuit_id === circuitId) {
        await useMultiSimStore.getState().loadLatestResult(circuitId).catch(() => {
          useMultiSimStore.getState().clearResults()
        })
      }
      if (pid) {
        const [list, detail] = await Promise.all([
          projectsApi.listProjects(),
          projectsApi.getProjectDetail(pid),
        ])
        set({ projects: list, activeProjectDetail: detail, isMutating: false })
      } else {
        set({ isMutating: false })
      }
    } catch (err) {
      set({
        isMutating: false,
        error: err instanceof Error ? err.message : 'Failed to delete simulation run.',
      })
      throw err
    }
  },

  clearCircuitChatInProject: async (circuitId) => {
    const pid = get().activeProjectId
    set({ isMutating: true, error: null })
    try {
      await agentApi.clearAgentHistory(circuitId)
      if (useCircuitStore.getState().circuit?.circuit_id === circuitId) {
        useAgentStore.getState().reset()
      }
      if (pid) {
        const [list, detail] = await Promise.all([
          projectsApi.listProjects(),
          projectsApi.getProjectDetail(pid),
        ])
        set({ projects: list, activeProjectDetail: detail, isMutating: false })
      } else {
        set({ isMutating: false })
      }
    } catch (err) {
      set({
        isMutating: false,
        error: err instanceof Error ? err.message : 'Failed to clear AI chat history.',
      })
      throw err
    }
  },

  clearError: () => set({ error: null }),
  resetAll: () => {
    clearWorkspaceCircuitState()
    set({
      projects: [],
      activeProjectId: null,
      activeProjectDetail: null,
      isLoadingProjects: false,
      isLoadingDetail: false,
      isMutating: false,
      error: null,
    })
  },
}))
