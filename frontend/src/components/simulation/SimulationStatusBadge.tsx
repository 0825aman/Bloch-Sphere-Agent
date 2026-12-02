/**
 * SimulationStatusBadge — Phase 3
 *
 * Small badge showing the current simulation status.
 * Rendered in TopNav.
 */

import { useMultiSimStore } from '../../store/multiSimStore'
import type { ExecutionStatus } from '../../types/simulation'

const STATUS_CONFIG: Record<ExecutionStatus, { label: string; color: string }> = {
  idle:      { label: 'idle',       color: 'text-ql-text-muted' },
  running:   { label: 'running…',   color: 'text-ql-yellow animate-pulse' },
  completed: { label: 'simulated',  color: 'text-ql-green' },
  failed:    { label: 'failed',     color: 'text-ql-red' },
}

export default function SimulationStatusBadge() {
  const { status, error } = useMultiSimStore()
  const cfg = STATUS_CONFIG[status]

  return (
    <span
      className={`text-[10px] font-mono ${cfg.color} inline-flex items-center gap-1 max-w-[260px] truncate`}
      title={status === 'failed' && error ? error : cfg.label}
      role={status === 'failed' ? 'status' : undefined}
    >
      <span>{cfg.label}</span>
      {status === 'failed' && error && (
        <span className="text-ql-red/90 truncate">· {error}</span>
      )}
    </span>
  )
}
