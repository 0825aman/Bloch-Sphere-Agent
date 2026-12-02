// QubitLane — custom React Flow node representing a qubit's horizontal wire
// Fixed Y position; not draggable. Spans the full visible width.

import type { NodeProps, Node } from '@xyflow/react'
import type { Qubit } from '../../types/circuit'
import { useUIStore } from '../../store/uiStore'

export interface QubitLaneFields extends Record<string, unknown> {
  qubit: Qubit
  totalSteps: number
}
export type QubitLaneData = Node<QubitLaneFields, 'qubitLane'>

export const LANE_HEIGHT = 80    // px per qubit row
export const COLUMN_WIDTH = 80   // px per circuit step

export default function QubitLane({ data }: NodeProps<QubitLaneData>) {
  const fields = data as unknown as QubitLaneFields
  const qubit = fields.qubit
  const selectQubit = useUIStore((s) => s.selectQubit)
  const selectedQubitId = useUIStore((s) => s.selectedQubitId)
  const isSelected = selectedQubitId === qubit.id

  return (
    <div
      className="flex items-center"
      style={{ height: LANE_HEIGHT, width: Math.max(fields.totalSteps * COLUMN_WIDTH + 200, 400) }}
      onClick={() => selectQubit(qubit.id)}
    >
      {/* Qubit label */}
      <div
        className={`flex items-center justify-center shrink-0 w-14 h-10 rounded
                    text-xs font-mono font-bold border select-none cursor-pointer
                    transition-colors duration-100
                    ${isSelected
                      ? 'border-ql-accent text-ql-accent bg-ql-accent/10'
                      : 'border-ql-border text-ql-text-muted bg-ql-surface-2 hover:border-ql-border-2'
                    }`}
        title={`Initial state: ${qubit.initial_state}`}
      >
        {qubit.label}
      </div>

      {/* Horizontal wire line */}
      <div
        className="flex-1 h-px bg-ql-border-2 ml-2"
        style={{ minWidth: 60 }}
      />
    </div>
  )
}
