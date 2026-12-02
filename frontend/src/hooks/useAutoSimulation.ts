/**
 * useAutoSimulation — Phase 3
 *
 * Automatically triggers a full simulation whenever the circuit changes,
 * subject to the following rules:
 *
 *   - Only runs for circuits with ≤ AUTO_SIM_MAX_QUBITS qubits.
 *   - Only runs when the circuit is valid (no errors from circuitStore).
 *   - Debounced: waits AUTO_SIM_DEBOUNCE_MS after the last change.
 *   - Does not run if a simulation is already in progress.
 *
 * For circuits > AUTO_SIM_MAX_QUBITS qubits the user must press Run manually.
 */

import { useEffect, useRef } from 'react'
import { useCircuitStore } from '../store/circuitStore'
import { useMultiSimStore } from '../store/multiSimStore'

const AUTO_SIM_MAX_QUBITS = 5
const AUTO_SIM_DEBOUNCE_MS = 500

export function useAutoSimulation(): void {
  const { circuit, validationIssues } = useCircuitStore()
  const runSimulation = useMultiSimStore((s) => s.runSimulation)

  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null)
  const lastTriggeredKeyRef = useRef<string | null>(null)

  const circuitId = circuit?.circuit_id ?? null
  const circuitVersion = circuit?.version ?? null
  const numQubits = circuit?.num_qubits ?? 0
  // Check for validation errors (warnings are allowed)
  const hasErrors = validationIssues.some((i) => i.severity === 'error')

  useEffect(() => {
    if (!circuitId || circuitVersion === null) {
      if (!circuitId) lastTriggeredKeyRef.current = null
      return
    }
    if (numQubits > AUTO_SIM_MAX_QUBITS) return
    if (hasErrors) return

    const triggerKey = `${circuitId}:${circuitVersion}`
    if (lastTriggeredKeyRef.current === triggerKey) return

    // Debounce
    if (timerRef.current) clearTimeout(timerRef.current)
    timerRef.current = setTimeout(() => {
      const simState = useMultiSimStore.getState()
      if (simState.isRunning) return
      if (
        simState.currentResult &&
        simState.currentResult.circuit_id === circuitId &&
        simState.currentResult.circuit_version === circuitVersion &&
        !simState.currentResult.is_stale
      ) {
        lastTriggeredKeyRef.current = triggerKey
        return
      }
      lastTriggeredKeyRef.current = triggerKey
      runSimulation(circuitId, circuitVersion).catch(() => {})
    }, AUTO_SIM_DEBOUNCE_MS)

    return () => {
      if (timerRef.current) clearTimeout(timerRef.current)
    }
  // Intentionally omit isRunning from deps so completing/failing a run never re-triggers the same version.
  }, [circuitId, circuitVersion, numQubits, hasErrors, runSimulation])
}
