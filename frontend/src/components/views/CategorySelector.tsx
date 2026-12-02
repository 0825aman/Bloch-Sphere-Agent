/**
 * CategorySelector — accessible horizontal selector for QIS, Opt, Sim, and ML domains.
 * Follows design.md §8 guidance: keyboard navigation, visible focus, non-color selected indicator.
 */

import type { KeyboardEvent } from 'react'
import type { ResourceCategory } from '../../store/uiStore'

const CATEGORIES: { key: ResourceCategory; label: string; title: string }[] = [
  { key: 'QIS', label: 'QIS', title: 'Quantum Information Science' },
  { key: 'Opt', label: 'Opt', title: 'Quantum Optimization' },
  { key: 'Sim', label: 'Sim', title: 'Quantum Simulation' },
  { key: 'ML',  label: 'ML',  title: 'AI-Assisted Circuit Analysis' },
]

interface Props {
  selected: ResourceCategory
  onSelect: (category: ResourceCategory) => void
}

export default function CategorySelector({ selected, onSelect }: Props) {
  const handleKeyDown = (e: KeyboardEvent<HTMLButtonElement>, idx: number) => {
    if (e.key === 'ArrowRight') {
      e.preventDefault()
      onSelect(CATEGORIES[(idx + 1) % CATEGORIES.length].key)
    } else if (e.key === 'ArrowLeft') {
      e.preventDefault()
      onSelect(CATEGORIES[(idx - 1 + CATEGORIES.length) % CATEGORIES.length].key)
    }
  }

  return (
    <div
      className="flex items-center overflow-x-auto border-b border-ql-border gap-1"
      role="tablist"
      aria-label="Domain category selector"
    >
      {CATEGORIES.map((cat, idx) => {
        const isSelected = selected === cat.key
        return (
          <button
            key={cat.key}
            type="button"
            role="tab"
            aria-selected={isSelected}
            tabIndex={isSelected ? 0 : -1}
            title={cat.title}
            onClick={() => onSelect(cat.key)}
            onKeyDown={(e) => handleKeyDown(e, idx)}
            className={[
              'px-4 py-2.5 text-sm whitespace-nowrap border-b-2 transition-colors shrink-0',
              isSelected
                ? 'border-ql-accent text-ql-text font-semibold bg-ql-surface/70'
                : 'border-transparent text-ql-text-muted hover:text-ql-text hover:bg-ql-surface/40',
            ].join(' ')}
          >
            <span>{cat.label}</span>
            {isSelected && (
              <span className="sr-only"> (selected)</span>
            )}
          </button>
        )
      })}
    </div>
  )
}
