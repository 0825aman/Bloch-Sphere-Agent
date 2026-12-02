// ValidationPanel — shows circuit validation errors and warnings
// Clicking an issue highlights the relevant gate in the editor

import { useCircuitStore } from '../../store/circuitStore'
import { useUIStore } from '../../store/uiStore'
import type { ValidationIssue } from '../../types/circuit'

export default function ValidationPanel() {
  const validationIssues = useCircuitStore((s) => s.validationIssues)
  const circuit = useCircuitStore((s) => s.circuit)
  const selectGate = useUIStore((s) => s.selectGate)

  const errors = validationIssues.filter((i) => i.severity === 'error')
  const warnings = validationIssues.filter((i) => i.severity === 'warning')

  if (!circuit) {
    return (
      <div className="flex items-center px-4 py-2 text-xs text-ql-text-muted">
        No circuit loaded
      </div>
    )
  }

  if (validationIssues.length === 0) {
    return (
      <div className="flex items-center gap-2 px-4 py-2 text-xs text-ql-green">
        <span>✓</span>
        <span>Circuit is valid — no issues found</span>
      </div>
    )
  }

  return (
    <div className="flex flex-col px-3 py-2 gap-1">
      {errors.map((issue, idx) => (
        <IssueRow key={`err-${idx}`} issue={issue} onSelectGate={selectGate} />
      ))}
      {warnings.map((issue, idx) => (
        <IssueRow key={`warn-${idx}`} issue={issue} onSelectGate={selectGate} />
      ))}
    </div>
  )
}

function IssueRow({
  issue,
  onSelectGate,
}: {
  issue: ValidationIssue
  onSelectGate: (gateId: string | null) => void
}) {
  const isError = issue.severity === 'error'
  const icon = isError ? '✕' : '⚠'
  const colorClass = isError ? 'text-ql-red' : 'text-ql-yellow'
  const borderClass = isError ? 'border-ql-red/30' : 'border-ql-yellow/30'
  const bgClass = isError ? 'bg-ql-red/5' : 'bg-ql-yellow/5'

  const handleClick = () => {
    if (issue.gate_ids.length > 0) {
      onSelectGate(issue.gate_ids[0])
    }
  }

  return (
    <button
      className={`flex items-start gap-2 px-2 py-1.5 rounded border ${borderClass} ${bgClass}
                  text-left w-full hover:opacity-80 transition-opacity duration-100`}
      onClick={handleClick}
      title={issue.suggestion ?? 'Click to highlight gate'}
    >
      <span className={`${colorClass} text-xs mt-0.5 shrink-0 font-bold`}>{icon}</span>
      <div className="flex flex-col min-w-0">
        <span className={`text-xs ${colorClass} font-mono`}>{issue.code}</span>
        <span className="text-[11px] text-ql-text-muted truncate">{issue.message}</span>
        {issue.suggestion && (
          <span className="text-[10px] text-ql-text-muted/60 italic truncate">{issue.suggestion}</span>
        )}
      </div>
    </button>
  )
}
