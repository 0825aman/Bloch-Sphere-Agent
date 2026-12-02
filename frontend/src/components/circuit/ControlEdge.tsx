// ControlEdge — custom React Flow edge drawing the vertical control-to-target line
// Used for CNOT, CZ, and CCX gates.

import type { EdgeProps } from '@xyflow/react'

export default function ControlEdge({
  sourceX,
  sourceY,
  targetX,
  targetY,
}: EdgeProps) {
  const x = (sourceX + targetX) / 2
  const minY = Math.min(sourceY, targetY)
  const maxY = Math.max(sourceY, targetY)

  return (
    <g>
      <line
        x1={x}
        y1={minY}
        x2={x}
        y2={maxY}
        stroke="var(--color-border-strong)"
        strokeWidth={2}
        strokeDasharray="none"
      />
      <circle
        cx={x}
        cy={sourceY}
        r={5}
        fill="var(--color-accent)"
        stroke="var(--color-accent)"
        strokeWidth={1}
      />
    </g>
  )
}

