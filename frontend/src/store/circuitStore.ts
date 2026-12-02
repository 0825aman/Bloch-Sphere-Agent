// Circuit state store — canonical circuit data and all mutation actions
// All mutations go through the backend API first (server-authoritative)

import { create } from 'zustand'
import type { Circuit, GateTypeName, ValidationIssue, ValidationResult } from '../types/circuit'
import * as circuitApi from '../api/circuitApi'

interface CircuitState {
  // Data
  circuit: Circuit | null
  isLoading: boolean
  isSaving: boolean
  error: string | null
  validationIssues: ValidationIssue[]

  // Actions — circuit lifecycle
  loadCircuit: (circuitId: string) => Promise<void>
  createCircuit: (name: string, numQubits: number, projectId?: string) => Promise<Circuit>
  setCircuit: (circuit: Circuit) => void
  clearCircuit: () => void

  // Actions — gate mutations
  addGate: (
    gateType: GateTypeName,
    targetQubitId: string,
    step: number,
    controlQubitId?: string,
    params?: { theta?: number; phi?: number; lam?: number }
  ) => Promise<void>
  removeGate: (gateId: string) => Promise<void>
  moveGate: (gateId: string, newStep: number, newTargetQubitId: string) => Promise<void>
  updateGateParams: (gateId: string, params: { theta?: number; phi?: number; lam?: number }) => Promise<void>
  replaceGate: (gateId: string, newGateType: GateTypeName) => Promise<void>

  // Actions — qubit mutations
  addQubit: (label?: string, initialState?: string) => Promise<void>
  removeQubit: (qubitId: string) => Promise<void>

  // Actions — history
  undo: () => Promise<void>

  // Actions — validation
  validateCircuit: () => Promise<ValidationResult | null>
  setValidationIssues: (issues: ValidationIssue[]) => void
}

export const useCircuitStore = create<CircuitState>((set, get) => ({
  circuit: null,
  isLoading: false,
  isSaving: false,
  error: null,
  validationIssues: [],

  // ── Circuit lifecycle ────────────────────────────────────────────────────

  loadCircuit: async (circuitId) => {
    set({ isLoading: true, error: null })
    try {
      const circuit = await circuitApi.getCircuit(circuitId)
      set({ circuit, isLoading: false })
    } catch (err) {
      set({ isLoading: false, error: String(err) })
    }
  },

  createCircuit: async (name, numQubits, projectId) => {
    set({ isLoading: true, error: null })
    try {
      const circuit = await circuitApi.createCircuit(name, numQubits, projectId)
      set({ circuit, isLoading: false })
      return circuit
    } catch (err) {
      set({ isLoading: false, error: String(err) })
      throw err
    }
  },

  setCircuit: (circuit) => set({ circuit }),
  clearCircuit: () => set({ circuit: null, validationIssues: [] }),

  // ── Gate mutations ───────────────────────────────────────────────────────

  addGate: async (gateType, targetQubitId, step, controlQubitId, params) => {
    const { circuit } = get()
    if (!circuit) return
    set({ isSaving: true, error: null })
    try {
      const updated = await circuitApi.addGate(circuit.circuit_id, {
        gate_type: gateType,
        target_qubit_id: targetQubitId,
        step,
        control_qubit_id: controlQubitId,
        parameters: params,
        circuit_version: circuit.version,
      })
      set({ circuit: updated, isSaving: false })
      // Auto-validate after every mutation
      await get().validateCircuit()
    } catch (err) {
      set({ isSaving: false, error: String(err) })
      throw err
    }
  },

  removeGate: async (gateId) => {
    const { circuit } = get()
    if (!circuit) return
    set({ isSaving: true, error: null })
    try {
      const updated = await circuitApi.removeGate(circuit.circuit_id, gateId)
      set({ circuit: updated, isSaving: false })
      await get().validateCircuit()
    } catch (err) {
      set({ isSaving: false, error: String(err) })
      throw err
    }
  },

  moveGate: async (gateId, newStep, newTargetQubitId) => {
    const { circuit } = get()
    if (!circuit) return
    set({ isSaving: true, error: null })
    try {
      const updated = await circuitApi.moveGate(circuit.circuit_id, gateId, {
        new_step: newStep,
        new_target_qubit_id: newTargetQubitId,
        circuit_version: circuit.version,
      })
      set({ circuit: updated, isSaving: false })
      await get().validateCircuit()
    } catch (err) {
      set({ isSaving: false, error: String(err) })
      throw err
    }
  },

  updateGateParams: async (gateId, params) => {
    const { circuit } = get()
    if (!circuit) return
    set({ isSaving: true, error: null })
    try {
      const updated = await circuitApi.updateGateParams(circuit.circuit_id, gateId, {
        parameters: params,
        circuit_version: circuit.version,
      })
      set({ circuit: updated, isSaving: false })
    } catch (err) {
      set({ isSaving: false, error: String(err) })
      throw err
    }
  },

  replaceGate: async (gateId, newGateType) => {
    const { circuit } = get()
    if (!circuit) return
    set({ isSaving: true, error: null })
    try {
      const updated = await circuitApi.replaceGate(circuit.circuit_id, gateId, {
        new_gate_type: newGateType,
        circuit_version: circuit.version,
      })
      set({ circuit: updated, isSaving: false })
      await get().validateCircuit()
    } catch (err) {
      set({ isSaving: false, error: String(err) })
      throw err
    }
  },

  // ── Qubit mutations ──────────────────────────────────────────────────────

  addQubit: async (label, initialState) => {
    const { circuit } = get()
    if (!circuit) return
    set({ isSaving: true, error: null })
    try {
      const updated = await circuitApi.addQubit(circuit.circuit_id, {
        label,
        initial_state: initialState as any,
        circuit_version: circuit.version,
      })
      set({ circuit: updated, isSaving: false })
    } catch (err) {
      set({ isSaving: false, error: String(err) })
      throw err
    }
  },

  removeQubit: async (qubitId) => {
    const { circuit } = get()
    if (!circuit) return
    set({ isSaving: true, error: null })
    try {
      const updated = await circuitApi.removeQubit(circuit.circuit_id, qubitId)
      set({ circuit: updated, isSaving: false })
    } catch (err) {
      set({ isSaving: false, error: String(err) })
      throw err
    }
  },

  // ── History ──────────────────────────────────────────────────────────────

  undo: async () => {
    const { circuit } = get()
    if (!circuit) return
    set({ isSaving: true, error: null })
    try {
      const reverted = await circuitApi.undo(circuit.circuit_id)
      set({ circuit: reverted, isSaving: false })
      await get().validateCircuit()
    } catch (err) {
      set({ isSaving: false, error: String(err) })
      throw err
    }
  },

  // ── Validation ───────────────────────────────────────────────────────────

  validateCircuit: async () => {
    const { circuit } = get()
    if (!circuit) return null
    try {
      const result = await circuitApi.validateCircuit(circuit.circuit_id)
      const allIssues = [...result.errors, ...result.warnings]
      set({ validationIssues: allIssues })
      return result
    } catch {
      return null
    }
  },

  setValidationIssues: (issues) => set({ validationIssues: issues }),
}))
