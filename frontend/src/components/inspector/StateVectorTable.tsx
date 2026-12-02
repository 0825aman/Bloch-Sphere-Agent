/**
 * StateVectorTable — Phase 3
 *
 * Displays the full statevector as a table:
 *   Basis | Re(α) | Im(α) | |α|² (probability)
 *
 * Rows with probability below THRESHOLD are shown faded.
 */

import type { BasisStateAmplitude } from '../../types/simulation'

interface Props {
  amplitudes: BasisStateAmplitude[]
}

const THRESHOLD = 0.0001

function fmt(n: number): string {
  if (Math.abs(n) < 1e-10) return '0'
  return n.toFixed(4)
}

function fmtComplex(re: number, im: number): string {
  if (Math.abs(re) < 1e-10 && Math.abs(im) < 1e-10) return '0'
  if (Math.abs(im) < 1e-10) return fmt(re)
  if (Math.abs(re) < 1e-10) return `${fmt(im)}i`
  const sign = im >= 0 ? '+' : ''
  return `${fmt(re)}${sign}${fmt(im)}i`
}

export default function StateVectorTable({ amplitudes }: Props) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-[10px] font-mono border-collapse">
        <thead>
          <tr className="text-ql-text-muted border-b border-ql-border">
            <th className="text-left px-2 py-1 font-semibold">Basis</th>
            <th className="text-right px-2 py-1 font-semibold">Amplitude</th>
            <th className="text-right px-2 py-1 font-semibold">P</th>
          </tr>
        </thead>
        <tbody>
          {amplitudes.map((amp) => {
            const dim = amp.probability < THRESHOLD
            return (
              <tr
                key={amp.basis}
                className={`border-b border-ql-border/40 ${dim ? 'opacity-30' : ''}`}
              >
                <td className="px-2 py-0.5 text-ql-accent">{amp.basis}</td>
                <td className="px-2 py-0.5 text-right text-ql-text">
                  {fmtComplex(amp.amplitude_re, amp.amplitude_im)}
                </td>
                <td className="px-2 py-0.5 text-right text-ql-text">
                  {(amp.probability * 100).toFixed(2)}%
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
