/**
 * PlatformFooter — semantic footer rendered across scrollable platform views (design.md §§8, 11).
 * Exposes documentation links, security/accessibility notes, and theme selection.
 */

import { useUIStore, type ThemeMode } from '../../store/uiStore'
import { docsUrl } from '../../api/base'

export default function PlatformFooter() {
  const setActiveView = useUIStore((s) => s.setActiveView)
  const themeMode = useUIStore((s) => s.themeMode)
  const setThemeMode = useUIStore((s) => s.setThemeMode)

  const themes: { mode: ThemeMode; label: string }[] = [
    { mode: 'light', label: 'Light' },
    { mode: 'system', label: 'System' },
    { mode: 'dark', label: 'Dark' },
  ]

  return (
    <footer className="border-t border-ql-border bg-ql-surface text-xs text-ql-text-muted mt-12">
      <div
        className="mx-auto py-10 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-8"
        style={{
          width: 'min(calc(100% - 2 * var(--page-gutter)), var(--content-max-width))',
        }}
      >
        <div>
          <div className="text-sm font-semibold text-ql-text mb-2">QubitLab Platform</div>
          <p className="leading-relaxed">
            Technical quantum circuit design workbench powered by deterministic Qiskit Aer simulation and server-isolated LangGraph assistance.
          </p>
        </div>

        <div>
          <div className="text-[11px] font-semibold uppercase tracking-wider text-ql-text mb-2.5">
            Workspaces &amp; Docs
          </div>
          <ul className="space-y-1.5">
            <li>
              <button
                type="button"
                onClick={() => setActiveView('composer')}
                className="text-ql-accent hover:underline"
              >
                Circuit Composer
              </button>
            </li>
            <li>
              <button
                type="button"
                onClick={() => setActiveView('workloads')}
                className="text-ql-accent hover:underline"
              >
                Simulation Workloads
              </button>
            </li>
            <li>
              <button
                type="button"
                onClick={() => setActiveView('learn')}
                className="text-ql-accent hover:underline"
              >
                Documentation &amp; Gate Reference
              </button>
            </li>
            <li>
              <a
                href={docsUrl()}
                target="_blank"
                rel="noreferrer"
                className="text-ql-accent hover:underline"
              >
                FastAPI OpenAPI Reference ↗
              </a>
            </li>
          </ul>
        </div>

        <div>
          <div className="text-[11px] font-semibold uppercase tracking-wider text-ql-text mb-2.5">
            Security &amp; Accessibility
          </div>
          <ul className="space-y-1.5">
            <li>LLM API keys isolated on server backend</li>
            <li>WCAG 2.2 AA contrast &amp; keyboard navigation</li>
            <li>Respects OS reduced-motion preferences</li>
          </ul>
        </div>

        <div>
          <div className="text-[11px] font-semibold uppercase tracking-wider text-ql-text mb-2.5">
            Appearance
          </div>
          <div
            className="inline-flex rounded border border-ql-border bg-ql-bg overflow-hidden"
            role="radiogroup"
            aria-label="Footer theme selector"
          >
            {themes.map((t) => {
              const active = themeMode === t.mode
              return (
                <button
                  key={t.mode}
                  type="button"
                  role="radio"
                  aria-checked={active}
                  onClick={() => setThemeMode(t.mode)}
                  className={`px-3 py-1.5 text-xs transition-colors ${
                    active
                      ? 'bg-ql-accent/15 text-ql-accent font-semibold'
                      : 'text-ql-text-muted hover:text-ql-text'
                  }`}
                >
                  {t.label}
                </button>
              )
            })}
          </div>
        </div>
      </div>
    </footer>
  )
}
