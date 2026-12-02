/**
 * SelectedQubitInfo — Phase 3
 *
 * Shows the ReducedQubitState for the currently selected qubit.
 * Displayed below the Bloch sphere when in circuit mode.
 */

import type { ReducedQubitState } from '../../types/simulation'
import { cleanZero } from '../../utils/blochCoordinates'

interface Props {
  qubitState: ReducedQubitState
}

export default function SelectedQubitInfo({ qubitState }: Props) {
  const { bloch_vector: bv, purity, is_mixed, theta_deg, phi_deg, state_label, qubit_id } = qubitState

  return (
    <div className="bg-ql-bg border border-ql-border rounded px-2 py-1.5 font-mono text-[10px] space-y-0.5">
      <div className="flex justify-between">
        <span className="text-ql-text-muted">Qubit</span>
        <span className="text-ql-accent font-bold">{qubit_id}</span>
      </div>
      <div className="flex justify-between">
        <span className="text-ql-text-muted">State</span>
        <span className="text-ql-text">{state_label}</span>
      </div>
      <div className="flex justify-between">
        <span className="text-ql-text-muted">Bloch (x,y,z)</span>
        <span className="text-ql-text">
          ({cleanZero(bv.x).toFixed(3)},
          {' '}{cleanZero(bv.y).toFixed(3)},
          {' '}{cleanZero(bv.z).toFixed(3)})
        </span>
      </div>
      <div className="flex justify-between">
        <span className="text-ql-text-muted">θ, φ</span>
        <span className="text-ql-text">{theta_deg.toFixed(1)}°, {phi_deg.toFixed(1)}°</span>
      </div>
      <div className="flex justify-between">
        <span className="text-ql-text-muted">Purity</span>
        <span className={is_mixed ? 'text-amber-700 dark:text-amber-400' : 'text-ql-green'}>
          {purity.toFixed(4)}{is_mixed ? ' (mixed)' : ' (pure)'}
        </span>
      </div>
    </div>
  )
}
