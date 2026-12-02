/**
 * QubitSelector — Phase 3
 *
 * Renders a row of qubit selector buttons when the circuit has multiple qubits.
 * Clicking a button updates multiSimStore.selectedQubitIndex.
 *
 * Shows purity as a small coloured indicator:
 *   green  = pure  (purity ≥ 0.9999)
 *   orange = mixed (entangled or decoherent)
 */

import { useMultiSimStore } from '../../store/multiSimStore'
import { useCircuitStore } from '../../store/circuitStore'

export default function QubitSelector() {
  const { currentResult, selectedQubitIndex, setSelectedQubitIndex } = useMultiSimStore()
  const { circuit } = useCircuitStore()

  if (!circuit || circuit.num_qubits <= 1) return null
  if (!currentResult) return null

  return (
    <div className="shrink-0 px-2 py-1.5 border-b border-ql-border flex flex-wrap gap-1">
      {circuit.qubits.map((q) => {
        const qubitState = currentResult.per_qubit.find((pq) => pq.qubit_id === q.id)
        const isPure = qubitState ? qubitState.purity >= 0.9999 : true
        const isSelected = selectedQubitIndex === q.index

        return (
          <button
            key={q.id}
            onClick={() => setSelectedQubitIndex(q.index)}
            className={[
              'flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-mono border transition-all',
              isSelected
                ? 'bg-ql-accent border-ql-accent text-ql-bg font-bold'
                : 'bg-ql-surface border-ql-border text-ql-text-muted hover:border-ql-accent hover:text-ql-text',
            ].join(' ')}
            title={qubitState ? `Purity: ${qubitState.purity.toFixed(4)}` : q.label}
          >
            {/* Purity dot */}
            <span
              className={`w-1.5 h-1.5 rounded-full ${isPure ? 'bg-green-400' : 'bg-orange-400'}`}
            />
            {q.label}
          </button>
        )
      })}

      {currentResult.entanglement_info.is_entangled && (
        <span className="ml-auto text-[10px] text-orange-400 self-center font-mono">
          ⊗ entangled
        </span>
      )}
    </div>
  )
}
