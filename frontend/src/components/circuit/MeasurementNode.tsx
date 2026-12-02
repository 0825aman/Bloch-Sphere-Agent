// MeasurementNode — custom React Flow node for the Measure gate
// Renders the standard measurement symbol (meter icon) using theme-aware SVG strokes

import type { NodeProps, Node } from '@xyflow/react'
import { useUIStore } from '../../store/uiStore'
import { useCircuitStore } from '../../store/circuitStore'
import type { Gate } from '../../types/circuit'

export type MeasurementNodeData = Node<{ gate: Gate }, 'measurement'>

export default function MeasurementNode({ data, selected }: NodeProps<MeasurementNodeData>) {
  const gate = (data as unknown as { gate: Gate }).gate
  const selectGate = useUIStore((s) => s.selectGate)
  const removeGate = useCircuitStore((s) => s.removeGate)

  const handleDelete = (e: React.MouseEvent) => {
    e.stopPropagation()
    removeGate(gate.id).catch(() => {})
  }

  return (
    <div
      className="relative group"
      style={{ width: 40, height: 40 }}
      onClick={() => selectGate(gate.id)}
    >
      <div
        className={`flex items-center justify-center w-10 h-10 rounded border-2 select-none cursor-pointer
                    transition-colors duration-100
                    ${selected
                      ? 'border-ql-accent bg-ql-accent/10'
                      : 'border-ql-border-2 bg-ql-surface-2'
                    }`}
      >
        <svg width="22" height="18" viewBox="0 0 22 18" fill="none" aria-hidden="true">
          <rect x="1" y="8" width="20" height="9" rx="2" stroke="var(--color-text-secondary)" strokeWidth="1.5" />
          <path d="M11 15 L11 7" stroke="var(--color-text-secondary)" strokeWidth="1.5" />
          <path d="M4 15 A7 7 0 0 1 18 15" stroke="var(--color-accent)" strokeWidth="1.5" fill="none" />
          <line x1="11" y1="15" x2="17" y2="9" stroke="var(--color-accent)" strokeWidth="1.5" strokeLinecap="round" />
        </svg>
      </div>

      <button
        type="button"
        className="absolute -top-1.5 -right-1.5 w-4 h-4 rounded-full bg-ql-red text-white text-[9px]
                   font-bold flex items-center justify-center opacity-0 group-hover:opacity-100
                   transition-opacity duration-100 z-10"
        onClick={handleDelete}
        aria-label="Remove measurement"
        title="Remove measurement"
      >
        ×
      </button>
    </div>
  )
}

