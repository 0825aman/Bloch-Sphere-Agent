/**
 * LearnDocsView — Documentation, Tutorials, and Gate / API Reference (design.md §§2, 8, 11).
 */

import { useUIStore } from '../../store/uiStore'
import { GATE_REFERENCE_ROWS, PLATFORM_RESOURCES, CATEGORY_INFO } from '../../data/platformResources'
import CategorySelector from './CategorySelector'
import PlatformFooter from '../layout/PlatformFooter'

export default function LearnDocsView() {
  const {
    resourceSearch,
    setResourceSearch,
    selectedCategory,
    setSelectedCategory,
    setActiveView,
  } = useUIStore()

  const q = resourceSearch.trim().toLowerCase()

  const docs = PLATFORM_RESOURCES.filter((item) => {
    const matchQ =
      !q ||
      item.title.toLowerCase().includes(q) ||
      item.summary.toLowerCase().includes(q)
    const matchCat = q ? true : item.category === selectedCategory
    return matchQ && matchCat
  })

  const gates = GATE_REFERENCE_ROWS.filter((g) => {
    const matchQ =
      !q ||
      g.symbol.toLowerCase().includes(q) ||
      g.name.toLowerCase().includes(q) ||
      g.effect.toLowerCase().includes(q)
    const matchCat = q ? true : g.category === selectedCategory
    return matchQ && matchCat
  })

  return (
    <main className="flex-1 min-h-0 overflow-y-auto bg-ql-bg text-ql-text">
      <div
        className="mx-auto py-10 space-y-10"
        style={{
          width: 'min(calc(100% - 2 * var(--page-gutter)), var(--content-max-width))',
        }}
      >
        <section className="flex flex-col md:flex-row md:items-end justify-between gap-4 border-b border-ql-border pb-6">
          <div className="space-y-1">
            <div className="text-xs font-semibold uppercase tracking-wider text-ql-text-muted">
              Documentation, Tutorials &amp; API Reference
            </div>
            <h1 className="text-2xl sm:text-3xl font-normal text-ql-text">
              Learning &amp; Technical Reference
            </h1>
            <p className="text-sm text-ql-text-muted max-w-2xl">
              {CATEGORY_INFO[selectedCategory].intro}
            </p>
          </div>

          <div className="flex items-center gap-3 w-full md:w-auto">
            <input
              type="search"
              value={resourceSearch}
              onChange={(e) => setResourceSearch(e.target.value)}
              placeholder="Search docs & gates…"
              aria-label="Search documentation and gates"
              className="flex-1 md:w-64 h-10 px-3 rounded bg-ql-surface border border-ql-border text-sm text-ql-text
                         placeholder:text-ql-text-muted focus:outline-none focus:border-ql-accent"
            />
            <button
              type="button"
              onClick={() => setActiveView('composer')}
              className="nav-btn-primary px-4 py-2.5 text-xs shrink-0"
            >
              Open Composer
            </button>
          </div>
        </section>

        <CategorySelector selected={selectedCategory} onSelect={setSelectedCategory} />

        {/* Resource Cards */}
        <section className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {docs.map((item) => (
            <article key={item.id} className="resource-card flex flex-col justify-between gap-3">
              <div className="space-y-2">
                <div className="text-xs font-medium uppercase tracking-wider text-ql-text-muted">
                  {item.kind} · {item.category}
                </div>
                <h2 className="text-base font-medium text-ql-text">{item.title}</h2>
                <p className="text-sm text-ql-text-muted leading-relaxed">{item.summary}</p>
              </div>
              <div className="text-xs font-mono text-ql-text-muted pt-2 border-t border-ql-border/70">
                {item.meta}
              </div>
            </article>
          ))}
        </section>

        {/* Gate Matrix Reference Table */}
        <section className="resource-card space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-lg font-medium text-ql-text">Quantum Gate Reference</h2>
            <a
              href="http://localhost:8000/docs"
              target="_blank"
              rel="noreferrer"
              className="text-xs font-semibold text-ql-accent hover:underline"
            >
              Backend FastAPI OpenAPI Docs ↗
            </a>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="border-b border-ql-border text-ql-text-muted uppercase text-[11px] tracking-wider">
                  <th className="py-2 pr-4 font-semibold">Gate</th>
                  <th className="py-2 pr-4 font-semibold">Name</th>
                  <th className="py-2 pr-4 font-semibold">Operator</th>
                  <th className="py-2 font-semibold">Physical Effect</th>
                </tr>
              </thead>
              <tbody>
                {(gates.length > 0 ? gates : GATE_REFERENCE_ROWS).map((row) => (
                  <tr key={row.symbol} className="border-b border-ql-border/50">
                    <td className="py-2.5 pr-4 font-mono font-bold text-ql-accent">{row.symbol}</td>
                    <td className="py-2.5 pr-4 font-medium text-ql-text">{row.name}</td>
                    <td className="py-2.5 pr-4 font-mono text-ql-text-muted">{row.matrixSummary}</td>
                    <td className="py-2.5 text-ql-text-muted">{row.effect}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </div>

      <PlatformFooter />
    </main>
  )
}
