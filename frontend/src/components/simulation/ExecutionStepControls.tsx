/**
 * ExecutionStepControls — Phase 3
 *
 * Step-by-step execution controls for the bottom panel.
 * Shown when a step simulation run is active in multiSimStore.
 *
 * Controls:
 *   |<  First step
 *   <   Previous step
 *   >   Next step
 *   >|  Last step
 *
 * Shows current step number and total steps.
 */

import { useMultiSimStore } from '../../store/multiSimStore'
import { useCircuitStore } from '../../store/circuitStore'

export default function ExecutionStepControls() {
  const { stepRun, currentStepIndex, setCurrentStepIndex, runStepSimulation, isRunning } = useMultiSimStore()
  const { circuit } = useCircuitStore()

  const totalSteps = stepRun ? stepRun.steps.length : 0
  const isActive = stepRun !== null

  const goTo = (index: number) => setCurrentStepIndex(index)

  return (
    <div className="flex items-center gap-1.5 shrink-0">
      {/* Step button */}
      <button
        onClick={() => circuit && runStepSimulation(circuit.circuit_id, circuit.version).catch(() => {})}
        disabled={!circuit || isRunning}
        className="px-2 py-0.5 rounded text-[10px] bg-ql-surface border border-ql-border
                   text-ql-text-muted hover:text-ql-text hover:border-ql-accent
                   disabled:opacity-50 transition-all"
        title="Run step simulation"
      >
        {isRunning ? '…' : '⏭ Steps'}
      </button>

      {isActive && (
        <>
          {/* Navigation buttons */}
          <button
            onClick={() => goTo(0)}
            disabled={currentStepIndex === 0}
            className="step-btn"
            title="First step"
          >|◀</button>

          <button
            onClick={() => goTo(currentStepIndex - 1)}
            disabled={currentStepIndex === 0}
            className="step-btn"
            title="Previous step"
          >◀</button>

          <span className="text-[10px] font-mono text-ql-text-muted px-1 min-w-[52px] text-center">
            {currentStepIndex + 1} / {totalSteps}
          </span>

          <button
            onClick={() => goTo(currentStepIndex + 1)}
            disabled={currentStepIndex >= totalSteps - 1}
            className="step-btn"
            title="Next step"
          >▶</button>

          <button
            onClick={() => goTo(totalSteps - 1)}
            disabled={currentStepIndex >= totalSteps - 1}
            className="step-btn"
            title="Last step"
          >▶|</button>
        </>
      )}
    </div>
  )
}
