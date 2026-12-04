// QubitManager — add, remove qubits; with individual collapse toggle

import { useState } from 'react'
import { useCircuitStore } from '../../store/circuitStore'

export default function QubitManager() {
  const circuit = useCircuitStore((s) => s.circuit)
  const addQubit = useCircuitStore((s) => s.addQubit)
  const removeQubit = useCircuitStore((s) => s.removeQubit)
  const isSaving = useCircuitStore((s) => s.isSaving)
  const [isOpen, setIsOpen] = useState(true)

  return (
    <div data-tour="qubit-manager" className="flex flex-col shrink-0">
      {/* Section header with collapse toggle */}
      <div className="panel-section-header">
        <button
          className="flex items-center gap-1.5 flex-1 text-left min-w-0"
          onClick={() => setIsOpen((v) => !v)}
          title={isOpen ? 'Collapse qubits' : 'Expand qubits'}
        >
          <span className="text-[9px] text-ql-text-muted transition-transform duration-150"
                style={{ display: 'inline-block', transform: isOpen ? 'rotate(90deg)' : 'rotate(0deg)' }}>
            ▶
          </span>
          <span>Qubits {circuit ? `(${circuit.num_qubits})` : ''}</span>
        </button>

        {isOpen && circuit && (
          <button
            className="nav-btn text-[10px] py-0.5 px-1.5 ml-1 shrink-0"
            onClick={() => addQubit().catch(() => {})}
            disabled={isSaving || circuit.num_qubits >= 10}
            title="Add qubit"
          >
            + Add
          </button>
        )}
      </div>

      {/* Collapsible body */}
      {isOpen && (
        <div className="px-2 py-2 space-y-1">
          {!circuit ? (
            <p className="text-xs text-ql-text-muted px-1">No circuit loaded</p>
          ) : (
            circuit.qubits.map((qubit) => (
              <div
                key={qubit.id}
                className="flex items-center gap-2 px-2 py-1 rounded bg-ql-surface-2 border border-ql-border"
              >
                <span className="text-xs font-mono text-ql-text flex-1 truncate">{qubit.label}</span>
                <span className="text-[10px] font-mono text-ql-text-muted border border-ql-border rounded px-1 shrink-0">
                  {qubit.initial_state}
                </span>
                {circuit.num_qubits > 1 && (
                  <button
                    className="text-ql-text-muted hover:text-ql-red text-xs shrink-0"
                    onClick={() => removeQubit(qubit.id).catch(() => {})}
                    disabled={isSaving}
                    title="Remove qubit"
                  >
                    ×
                  </button>
                )}
              </div>
            ))
          )}
        </div>
      )}
    </div>
  )
}
