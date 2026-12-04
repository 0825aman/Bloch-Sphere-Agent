import { useEffect, useRef } from 'react'

interface FinishModalProps {
  totalSteps: number
  onBack: () => void
  onFinish: () => void
}

export default function FinishModal({ totalSteps, onBack, onFinish }: FinishModalProps) {
  const finishButtonRef = useRef<HTMLButtonElement>(null)
  const containerRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    finishButtonRef.current?.focus()
  }, [])

  const handleKeyDown = (e: React.KeyboardEvent<HTMLDivElement>) => {
    if (e.key !== 'Tab' || !containerRef.current) return
    const focusables = containerRef.current.querySelectorAll<HTMLElement>(
      'button:not([disabled]), [tabindex]:not([tabindex="-1"])',
    )
    if (focusables.length === 0) return
    const first = focusables[0]
    const last = focusables[focusables.length - 1]
    if (e.shiftKey && document.activeElement === first) {
      e.preventDefault()
      last.focus()
    } else if (!e.shiftKey && document.activeElement === last) {
      e.preventDefault()
      first.focus()
    }
  }

  return (
    <div
      className="fixed inset-0 z-[70] flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm transition-opacity duration-200 motion-reduce:transition-none"
      role="dialog"
      aria-modal="true"
      aria-labelledby="tour-finish-title"
      aria-describedby="tour-finish-desc"
    >
      <div
        ref={containerRef}
        onKeyDown={handleKeyDown}
        className="w-full max-w-md rounded-md border border-ql-border bg-ql-surface text-ql-text p-6 space-y-5 transition-transform duration-200 motion-reduce:transition-none"
        style={{ boxShadow: 'var(--shadow-dialog)' }}
      >
        <div className="space-y-2">
          <div className="flex items-center justify-between gap-2 text-[11px] font-mono text-ql-text-muted">
            <span className="text-ql-accent font-semibold uppercase tracking-wider">
              Tour Complete
            </span>
            <span>
              Step {totalSteps} of {totalSteps}
            </span>
          </div>
          <div className="h-1 w-full rounded bg-ql-surface-2 overflow-hidden">
            <div className="h-full w-full bg-ql-accent transition-all duration-200 motion-reduce:transition-none" />
          </div>
        </div>

        <div className="space-y-2">
          <h2 id="tour-finish-title" className="text-xl font-semibold text-ql-text">
            You are all set to build in QubitLab
          </h2>
          <p id="tour-finish-desc" className="text-xs text-ql-text-muted leading-relaxed">
            Recap: create isolated projects in Create Project, compose and simulate circuits with
            Qiskit &amp; 3D Bloch spheres, verify edits via AI Agent approvals, and replay this tour
            anytime from Settings or the top bar.
          </p>
        </div>

        <div className="flex items-center justify-between gap-2 pt-1">
          <button type="button" onClick={onBack} className="nav-btn text-xs">
            Back
          </button>
          <button
            ref={finishButtonRef}
            type="button"
            onClick={onFinish}
            className="nav-btn-primary px-4 py-1.5 text-xs font-semibold"
          >
            Get started
          </button>
        </div>
      </div>
    </div>
  )
}
