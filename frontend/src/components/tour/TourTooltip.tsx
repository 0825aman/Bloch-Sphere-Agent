import { useEffect, useRef } from 'react'
import type { TourPlacement } from './tourSteps'

interface TourTooltipProps {
  stepIndex: number
  totalSteps: number
  title: string
  description: string
  interactive?: boolean
  interactiveHint?: string
  targetRect: DOMRect | null
  placement: TourPlacement
  isMobile: boolean
  isSkipConfirmOpen: boolean
  canGoBack: boolean
  onBack: () => void
  onNext: () => void
  onSkip: () => void
  onCancelSkipConfirm: () => void
}

const TOOLTIP_WIDTH = 360
const ESTIMATED_HEIGHT = 235
const GAP = 14
const VIEWPORT_MARGIN = 12

function computeDesktopPosition(
  rect: DOMRect | null,
  preferred: TourPlacement,
): { top: number; left: number } {
  if (typeof window === 'undefined') return { top: 80, left: 24 }
  const vw = window.innerWidth
  const vh = window.innerHeight
  const width = Math.min(TOOLTIP_WIDTH, vw - VIEWPORT_MARGIN * 2)

  if (!rect || (rect.width === 0 && rect.height === 0) || preferred === 'center') {
    return {
      top: Math.max(VIEWPORT_MARGIN, Math.round((vh - ESTIMATED_HEIGHT) / 2)),
      left: Math.max(VIEWPORT_MARGIN, Math.round((vw - width) / 2)),
    }
  }

  const fitsBottom = rect.bottom + GAP + ESTIMATED_HEIGHT <= vh - VIEWPORT_MARGIN
  const fitsTop = rect.top - GAP - ESTIMATED_HEIGHT >= VIEWPORT_MARGIN
  const fitsRight = rect.right + GAP + width <= vw - VIEWPORT_MARGIN
  const fitsLeft = rect.left - GAP - width >= VIEWPORT_MARGIN

  let resolved = preferred
  if (preferred === 'bottom' && !fitsBottom) {
    resolved = fitsTop ? 'top' : fitsRight ? 'right' : fitsLeft ? 'left' : 'bottom'
  } else if (preferred === 'top' && !fitsTop) {
    resolved = fitsBottom ? 'bottom' : fitsRight ? 'right' : fitsLeft ? 'left' : 'top'
  } else if (preferred === 'right' && !fitsRight) {
    resolved = fitsLeft ? 'left' : fitsBottom ? 'bottom' : fitsTop ? 'top' : 'bottom'
  } else if (preferred === 'left' && !fitsLeft) {
    resolved = fitsRight ? 'right' : fitsBottom ? 'bottom' : fitsTop ? 'top' : 'bottom'
  }

  let top = VIEWPORT_MARGIN
  let left = VIEWPORT_MARGIN

  switch (resolved) {
    case 'bottom':
      top = rect.bottom + GAP
      left = rect.left + rect.width / 2 - width / 2
      break
    case 'top':
      top = rect.top - GAP - ESTIMATED_HEIGHT
      left = rect.left + rect.width / 2 - width / 2
      break
    case 'right':
      top = rect.top + rect.height / 2 - ESTIMATED_HEIGHT / 2
      left = rect.right + GAP
      break
    case 'left':
      top = rect.top + rect.height / 2 - ESTIMATED_HEIGHT / 2
      left = rect.left - GAP - width
      break
    default:
      top = (vh - ESTIMATED_HEIGHT) / 2
      left = (vw - width) / 2
  }

  return {
    top: Math.max(VIEWPORT_MARGIN, Math.min(Math.round(top), vh - ESTIMATED_HEIGHT - VIEWPORT_MARGIN)),
    left: Math.max(VIEWPORT_MARGIN, Math.min(Math.round(left), vw - width - VIEWPORT_MARGIN)),
  }
}

export default function TourTooltip({
  stepIndex,
  totalSteps,
  title,
  description,
  interactive,
  interactiveHint,
  targetRect,
  placement,
  isMobile,
  isSkipConfirmOpen,
  canGoBack,
  onBack,
  onNext,
  onSkip,
  onCancelSkipConfirm,
}: TourTooltipProps) {
  const containerRef = useRef<HTMLDivElement>(null)
  const nextButtonRef = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    if (
      containerRef.current &&
      typeof document !== 'undefined' &&
      !containerRef.current.contains(document.activeElement)
    ) {
      nextButtonRef.current?.focus()
    }
  }, [stepIndex])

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

  const pct = Math.round(((stepIndex + 1) / totalSteps) * 100)
  const pos = computeDesktopPosition(targetRect, placement)

  return (
    <div
      ref={containerRef}
      role="dialog"
      aria-modal="true"
      aria-labelledby="tour-step-title"
      aria-describedby="tour-step-desc"
      onKeyDown={handleKeyDown}
      style={
        isMobile
          ? { boxShadow: 'var(--shadow-dialog)' }
          : {
              top: pos.top,
              left: pos.left,
              width: 'min(360px, calc(100vw - 24px))',
              boxShadow: 'var(--shadow-dialog)',
            }
      }
      className={
        isMobile
          ? 'fixed inset-x-3 bottom-3 z-[70] rounded-md border border-ql-border bg-ql-surface text-ql-text p-4 space-y-3 transition-all duration-200 motion-reduce:transition-none'
          : 'fixed z-[70] rounded-md border border-ql-border bg-ql-surface text-ql-text p-4 space-y-3 transition-all duration-200 motion-reduce:transition-none'
      }
    >
      {/* Progress */}
      <div className="space-y-1.5">
        <div className="flex items-center justify-between gap-2 text-[11px] font-mono text-ql-text-muted">
          <span>
            Step {stepIndex + 1} of {totalSteps}
          </span>
          {interactive && (
            <span className="text-[10px] text-ql-accent font-semibold uppercase tracking-wider">
              Interactive
            </span>
          )}
        </div>
        <div className="h-1 w-full rounded bg-ql-surface-2 overflow-hidden">
          <div
            className="h-full bg-ql-accent transition-all duration-200 motion-reduce:transition-none"
            style={{ width: `${pct}%` }}
          />
        </div>
      </div>

      {/* Step Content */}
      <div className="space-y-1.5">
        <h3 id="tour-step-title" className="text-sm font-semibold text-ql-text">
          {title}
        </h3>
        <p id="tour-step-desc" className="text-xs text-ql-text-muted leading-relaxed">
          {description}
        </p>
        {interactive && interactiveHint && (
          <div className="rounded border border-ql-border bg-ql-bg px-2.5 py-1.5 text-[11px] text-ql-text">
            {interactiveHint}
          </div>
        )}
      </div>

      {/* Skip Confirmation (triggered by Esc) or Standard Controls */}
      {isSkipConfirmOpen ? (
        <div className="rounded border border-ql-border bg-ql-bg p-2.5 space-y-2 text-xs">
          <p className="text-ql-text">
            Skip the tour now? You can restart it anytime from Settings or the top bar.
          </p>
          <div className="flex items-center justify-end gap-2">
            <button type="button" onClick={onCancelSkipConfirm} className="nav-btn text-xs">
              Resume
            </button>
            <button type="button" onClick={onSkip} className="nav-btn-primary text-xs">
              Confirm skip
            </button>
          </div>
        </div>
      ) : (
        <div className="flex items-center justify-between gap-2 pt-1 border-t border-ql-border">
          <button
            type="button"
            onClick={onSkip}
            className="text-[11px] text-ql-text-muted hover:text-ql-text underline"
          >
            Skip tour
          </button>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={onBack}
              disabled={!canGoBack}
              className="nav-btn text-xs"
            >
              Back
            </button>
            <button
              ref={nextButtonRef}
              type="button"
              onClick={onNext}
              className="nav-btn-primary text-xs"
            >
              Next
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
