/**
 * EntanglementBadge — Phase 3
 * Shows an entanglement indicator derived from the simulation result.
 */

import type { EntanglementInfo } from '../../types/simulation'

interface Props {
  info: EntanglementInfo
  compact?: boolean
}

export default function EntanglementBadge({ info, compact = false }: Props) {
  if (!info.is_entangled) {
    return compact ? null : (
      <span className="text-[10px] text-ql-text-muted font-mono">separable</span>
    )
  }

  return (
    <span
      className="inline-flex items-center gap-1 text-[10px] font-mono text-orange-400"
      title={`Entangled pairs: ${info.entangled_pairs.map((p) => p.join('⊗')).join(', ')}`}
    >
      <span className="w-1.5 h-1.5 rounded-full bg-orange-400 inline-block" />
      entangled
      {!compact && info.entangled_pairs.length > 0 && (
        <span className="text-ql-text-muted ml-1">
          ({info.entangled_pairs.map((p) => p.join('⊗')).join(', ')})
        </span>
      )}
    </span>
  )
}
