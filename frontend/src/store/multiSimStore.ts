/**
 * multiSimStore — Phase 3 Zustand store for multi-qubit simulation state.
 *
 * This store is the canonical simulation state for the circuit workspace.
 * It is distinct from simulationStore (which handles the Phase 1 single-qubit
 * playground) and coexists with it.
 *
 * Canonical state:
 *   - Latest SimulationResult for the active circuit
 *   - Current step index (for step-by-step execution)
 *   - All step snapshots for the current run
 *   - Measurement results
 *   - Execution status
 *   - Selected qubit index (which Bloch sphere is displayed)
 */

import { create } from 'zustand'
import type {
  SimulationResult,
  SimulationEvidenceResponse,
  MeasurementResult,
  ExecutionStatus,
  StepSimResponse,
} from '../types/simulation'
import * as simApi from '../api/simulationApi'

interface MultiSimState {
  // Current simulation result (full circuit)
  currentResult: SimulationResult | null

  // Step-by-step state
  stepRun: StepSimResponse | null
  currentStepIndex: number      // which step snapshot is "active" in the UI

  // Measurement
  measurementResult: MeasurementResult | null
  isMeasuring: boolean

  // Execution metadata
  status: ExecutionStatus
  isRunning: boolean
  error: string | null

  // UI selection
  selectedQubitIndex: number    // which qubit's Bloch sphere to show
  evidence: SimulationEvidenceResponse | null

  // Actions
  setResult: (result: SimulationResult) => void
  setStepRun: (stepRun: StepSimResponse) => void
  setCurrentStepIndex: (index: number) => void
  setMeasurementResult: (result: MeasurementResult) => void
  setStatus: (status: ExecutionStatus) => void
  setError: (error: string | null) => void
  setRunning: (running: boolean) => void
  setSelectedQubitIndex: (index: number) => void
  clearResults: () => void

  // Async actions
  runSimulation: (circuitId: string, circuitVersion?: number) => Promise<void>
  runStepSimulation: (circuitId: string, circuitVersion?: number) => Promise<void>
  runMeasurement: (circuitId: string, shots?: number) => Promise<void>
  loadLatestResult: (circuitId: string) => Promise<void>
}

export const useMultiSimStore = create<MultiSimState>((set, get) => ({
  currentResult: null,
  stepRun: null,
  currentStepIndex: 0,
  measurementResult: null,
  isMeasuring: false,
  status: 'idle',
  isRunning: false,
  error: null,
  selectedQubitIndex: 0,
  evidence: null,

  setResult: (result) => set({ currentResult: result, status: 'completed', error: null }),

  setStepRun: (stepRun) => set({
    stepRun,
    currentStepIndex: 0,
    currentResult: stepRun.steps[0] ?? null,
    status: 'completed',
    error: null,
  }),

  setCurrentStepIndex: (index) => {
    const { stepRun } = get()
    if (!stepRun) return
    const clamped = Math.max(0, Math.min(index, stepRun.steps.length - 1))
    set({
      currentStepIndex: clamped,
      currentResult: stepRun.steps[clamped] ?? null,
    })
  },

  setMeasurementResult: (result) => set({ measurementResult: result, isMeasuring: false }),

  setStatus: (status) => set({ status }),

  setError: (error) => set({ error, isRunning: false, isMeasuring: false }),

  setRunning: (running) => set({ isRunning: running }),

  setSelectedQubitIndex: (index) => set({ selectedQubitIndex: index }),

  clearResults: () => set({
    currentResult: null,
    stepRun: null,
    currentStepIndex: 0,
    measurementResult: null,
    status: 'idle',
    error: null,
  }),

  // ── Async actions ──────────────────────────────────────────────────────────

  runSimulation: async (circuitId, circuitVersion) => {
    set({ isRunning: true, status: 'running', error: null })
    try {
      const response = await simApi.runSimulation({ circuit_id: circuitId, circuit_version: circuitVersion })
      set({
        currentResult: response.result,
        stepRun: null,
        currentStepIndex: 0,
        status: 'completed',
        isRunning: false,
        error: null,
      })
    } catch (err) {
      set({
        status: 'failed',
        isRunning: false,
        error: err instanceof Error ? err.message : 'Simulation failed',
      })
    }
  },

  runStepSimulation: async (circuitId, circuitVersion) => {
    set({ isRunning: true, status: 'running', error: null })
    try {
      const stepRun = await simApi.runStepSimulation({ circuit_id: circuitId, circuit_version: circuitVersion })
      set({
        stepRun,
        currentStepIndex: 0,
        currentResult: stepRun.steps[0] ?? null,
        status: 'completed',
        isRunning: false,
        error: null,
      })
    } catch (err) {
      set({
        status: 'failed',
        isRunning: false,
        error: err instanceof Error ? err.message : 'Step simulation failed',
      })
    }
  },

  runMeasurement: async (circuitId, shots = 1024) => {
    set({ isMeasuring: true, error: null })
    try {
      const { currentResult } = get()
      const result = await simApi.runMeasurement({
        circuit_id: circuitId,
        circuit_version: currentResult?.circuit_version,
        shots,
      })
      set({ measurementResult: result, isMeasuring: false })
    } catch (err) {
      set({
        isMeasuring: false,
        error: err instanceof Error ? err.message : 'Measurement failed',
      })
    }
  },

  loadLatestResult: async (circuitId) => {
    try {
      const ev = await simApi.getSimulationEvidence(circuitId)
      set({
        evidence: ev,
        currentResult: ev.statevector_result,
        measurementResult: ev.measurement_result,
        status: ev.latest_run?.status ?? (ev.statevector_result ? 'completed' : 'idle'),
      })
    } catch {
      try {
        const result = await simApi.getLatestSimulation(circuitId)
        set({ currentResult: result, status: 'completed' })
      } catch {
        // 404 means no prior simulation — not an error
      }
    }
  },
}))
