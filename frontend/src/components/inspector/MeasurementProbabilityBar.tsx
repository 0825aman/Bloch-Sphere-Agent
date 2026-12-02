/**
 * MeasurementProbabilityBar — Phase 3
 *
 * Visual bar chart of measurement probabilities.
 * Input: statevector amplitudes from SimulationResult.
 *
 * Shows all basis states with probability > THRESHOLD, sorted by probability desc.
 */

import type { BasisStateAmplitude } from '../../types/simulation'

interface Props {
  amplitudes: BasisStateAmplitude[]
  /** Hide states with probability below this threshold (default 0.001) */
  threshold?: number
}

const THRESHOLD = 0.001

export default function MeasurementProbabilityBar({ amplitudes, threshold = THRESHOLD }: Props) {
  const significant = amplitudes
    .filter((a) => a.probability >= threshold)
    .sort((a, b) => b.probability - a.probability)

  if (significant.length === 0) {
    return (
      <div className="text-[10px] text-ql-text-muted px-2 py-1">No significant amplitudes</div>
    )
  }

  const maxP = Math.max(...significant.map((a) => a.probability), 0.001)

  return (
    <div className="space-y-1">
      {significant.map((amp) => {
        const pct = (amp.probability / maxP) * 100
        const pctLabel = (amp.probability * 100).toFixed(1)

        return (
          <div key={amp.basis} className="flex items-center gap-2">
            {/* Basis label */}
            <span className="text-[10px] font-mono text-ql-text w-14 shrink-0 text-right">
              {amp.basis}
            </span>

            {/* Bar */}
            <div className="flex-1 h-3 bg-ql-surface-2 rounded overflow-hidden border border-ql-border">
              <div
                className="h-full bg-ql-accent/70 transition-all duration-300"
                style={{ width: `${pct}%` }}
              />
            </div>

            {/* Probability label */}
            <span className="text-[10px] font-mono text-ql-text w-10 shrink-0">
              {pctLabel}%
            </span>
          </div>
        )
      })}
    </div>
  )
}
