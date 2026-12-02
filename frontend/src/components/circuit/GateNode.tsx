// GateNode — custom React Flow node for a single-qubit or multi-qubit gate
// Rendered at the target qubit's row, column = step * COLUMN_WIDTH

import { useCallback } from 'react'
import type { NodeProps, Node } from '@xyflow/react'
import { useUIStore } from '../../store/uiStore'
import { useCircuitStore } from '../../store/circuitStore'
import type { Gate } from '../../types/circuit'
import { GATE_COLORS } from './gateColors'

export type GateNodeData = Node<{ gate: Gate }, 'gate'>

export default function GateNode({ data, selected }: NodeProps<GateNodeData>) {
  const gate = (data as { gate: Gate }).gate
  const selectGate = useUIStore((s) => s.selectGate)
  const removeGate = useCircuitStore((s) => s.removeGate)
  const validationIssues = useCircuitStore((s) => s.validationIssues)

  const issueForGate = validationIssues.find((i) => i.gate_ids.includes(gate.id))
  const hasError = issueForGate?.severity === 'error'
  const hasWarning = issueForGate?.severity === 'warning'

  const handleClick = useCallback(
    (e: React.MouseEvent) => {
      e.stopPropagation()
      selectGate(gate.id)
    },
    [gate.id, selectGate],
  )

  const handleDelete = useCallback(
    (e: React.MouseEvent) => {
      e.stopPropagation()
      removeGate(gate.id).catch(() => {})
    },
    [gate.id, removeGate],
  )

  // Visual style
  const { bg, border, text } = GATE_COLORS[gate.type] ?? GATE_COLORS.default
  let nodeClass = `gate-node ${bg} ${border} ${text}`
  if (selected) nodeClass += ' gate-node-selected'
  if (hasError) nodeClass += ' gate-node-error'
  else if (hasWarning) nodeClass += ' gate-node-warning'

  // Label: show rotation angle for Rx/Ry/Rz
  const label = gate.type
  const sublabel =
    gate.parameters.theta !== undefined && gate.parameters.theta !== null
      ? `${gate.parameters.theta.toFixed(2)}°`
      : ''

  return (
    <div
      className="relative group"
      style={{ width: 40, height: 40 }}
      onClick={handleClick}
      title={issueForGate?.message}
    >
      <div className={nodeClass} style={{ width: 40, height: 40 }}>
        <div className="flex flex-col items-center leading-none">
          <span className="text-[11px] font-bold">{label}</span>
          {sublabel && <span className="text-[8px] opacity-70">{sublabel}</span>}
        </div>
      </div>

      {/* Delete button — appears on hover */}
      <button
        className="absolute -top-1.5 -right-1.5 w-4 h-4 rounded-full bg-ql-red text-ql-bg text-[9px]
                   font-bold flex items-center justify-center opacity-0 group-hover:opacity-100
                   transition-opacity duration-100 z-10 hover:bg-red-400"
        onClick={handleDelete}
        title="Remove gate"
      >
        ×
      </button>

      {/* Validation indicator dot */}
      {hasError && (
        <span className="absolute -bottom-1 -right-1 w-2 h-2 rounded-full bg-ql-red" />
      )}
      {hasWarning && !hasError && (
        <span className="absolute -bottom-1 -right-1 w-2 h-2 rounded-full bg-ql-yellow" />
      )}
    </div>
  )
}
