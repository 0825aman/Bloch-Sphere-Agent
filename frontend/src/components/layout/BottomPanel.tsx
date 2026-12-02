/**
 * BottomPanel — Phase 4 & Phase 5
 *
 * Collapsible multi-tab drawer preserving Composer canvas ergonomics while
 * exposing:
 *   1. Validation      — circuit structural checks
 *   2. State Inspector — statevector, probabilities, density matrix, measurement
 *   3. AI Agent        — LangGraph assistant + inline human approval review
 *   4. Activity        — live timeline + approval manager
 *   5. Trace           — Source Explorer execution provenance
 *   6. History         — version timeline, semantic diff, non-destructive restore
 *   7. Export          — OpenQASM 2.0/3.0, JSON, CSV, Execution Report
 */

import { Suspense, lazy, useState } from 'react'
import { useUIStore } from '../../store/uiStore'
import { useMultiSimStore } from '../../store/multiSimStore'
import { useAgentStore } from '../../store/agentStore'
import ErrorBoundary from './ErrorBoundary'
import ValidationPanel from '../circuit/ValidationPanel'
import QuantumStateInspector from '../inspector/QuantumStateInspector'
import ExecutionStepControls from '../simulation/ExecutionStepControls'

const AgentChat = lazy(() => import('../agent/AgentChat'))
const AgentActivityPanel = lazy(() => import('../agent/AgentActivityPanel'))
const SourceTracePanel = lazy(() => import('../agent/SourceTracePanel'))
const CircuitHistoryPanel = lazy(() => import('../circuit/CircuitHistoryPanel'))
const ExportPanel = lazy(() => import('../circuit/ExportPanel'))

type Tab = 'validation' | 'inspector' | 'agent' | 'activity' | 'trace' | 'history' | 'export'

export default function BottomPanel() {
  const { isBottomPanelOpen, toggleBottomPanel } = useUIStore()
  const [activeTab, setActiveTab] = useState<Tab>('inspector')
  const { stepRun } = useMultiSimStore()
  const pendingCount = useAgentStore((s) => s.pendingApprovals.length)

  const TABS: { key: Tab; label: string; badge?: number }[] = [
    { key: 'validation', label: 'Validation' },
    { key: 'inspector', label: 'State Inspector' },
    { key: 'agent', label: 'AI Agent', badge: pendingCount > 0 ? pendingCount : undefined },
    { key: 'activity', label: 'Activity', badge: pendingCount > 0 ? pendingCount : undefined },
    { key: 'trace', label: 'Trace' },
    { key: 'history', label: 'History & Diff' },
    { key: 'export', label: 'Export' },
  ]

  const tallTabs: Tab[] = ['agent', 'activity', 'trace', 'history', 'export']
  const expandedHeight = tallTabs.includes(activeTab) ? 'h-80' : 'h-56'

  return (
    <div
      className={`flex flex-col border-t border-ql-border bg-ql-surface shrink-0 transition-all duration-200 ${
        isBottomPanelOpen ? expandedHeight : 'h-9'
      }`}
    >
      {/* Collapse handle + tab strip */}
      <div
        role="tablist"
        aria-label="Workspace Inspector and Agent Tabs"
        className="flex items-center h-9 border-b border-ql-border shrink-0 select-none overflow-x-auto"
      >
        <button
          type="button"
          className="flex items-center gap-1.5 px-3 h-full text-xs text-ql-text-muted hover:text-ql-text border-r border-ql-border shrink-0"
          onClick={toggleBottomPanel}
          aria-expanded={isBottomPanelOpen}
          aria-label={isBottomPanelOpen ? 'Collapse bottom panel' : 'Expand bottom panel'}
          title={isBottomPanelOpen ? 'Collapse panel' : 'Expand panel'}
        >
          <span>{isBottomPanelOpen ? '▼' : '▲'}</span>
        </button>

        {TABS.map((tab) => {
          const isSelected = activeTab === tab.key && isBottomPanelOpen
          return (
            <button
              key={tab.key}
              type="button"
              role="tab"
              id={`tab-${tab.key}`}
              aria-selected={isSelected}
              aria-controls={`tabpanel-${tab.key}`}
              onClick={() => {
                setActiveTab(tab.key)
                if (!isBottomPanelOpen) toggleBottomPanel()
              }}
              className={[
                'px-3 h-full text-xs border-r border-ql-border border-t-2 transition-colors whitespace-nowrap flex items-center gap-1.5',
                isSelected
                  ? 'border-t-ql-accent text-ql-text font-semibold bg-ql-bg'
                  : 'border-t-transparent font-medium text-ql-text-muted hover:text-ql-text',
              ].join(' ')}
            >
              <span>{tab.label}</span>
              {tab.badge !== undefined && (
                <span className="px-1.5 py-0.2 rounded-full text-[9px] font-bold bg-ql-yellow/20 text-ql-yellow border border-ql-yellow/40">
                  {tab.badge}
                </span>
              )}
            </button>
          )
        })}

        <div className="ml-auto pr-3 flex items-center shrink-0">
          {stepRun && <ExecutionStepControls />}
        </div>
      </div>

      {/* Tab content */}
      {isBottomPanelOpen && (
        <div
          role="tabpanel"
          id={`tabpanel-${activeTab}`}
          aria-labelledby={`tab-${activeTab}`}
          className="flex-1 min-h-0 overflow-hidden"
        >
          <ErrorBoundary fallbackTitle="Panel View Error">
            <Suspense
              fallback={
                <div className="h-full flex items-center justify-center text-xs text-ql-text-muted">
                  Loading panel…
                </div>
              }
            >
              {activeTab === 'validation' && (
                <div className="h-full overflow-auto">
                  <ValidationPanel />
                </div>
              )}

              {activeTab === 'inspector' && (
                <div className="h-full overflow-hidden">
                  <QuantumStateInspector />
                </div>
              )}

              {activeTab === 'agent' && (
                <div className="h-full overflow-hidden">
                  <AgentChat />
                </div>
              )}

              {activeTab === 'activity' && (
                <div className="h-full overflow-hidden">
                  <AgentActivityPanel />
                </div>
              )}

              {activeTab === 'trace' && (
                <div className="h-full overflow-hidden">
                  <SourceTracePanel />
                </div>
              )}

              {activeTab === 'history' && (
                <div className="h-full overflow-hidden">
                  <CircuitHistoryPanel />
                </div>
              )}

              {activeTab === 'export' && (
                <div className="h-full overflow-hidden">
                  <ExportPanel />
                </div>
              )}
            </Suspense>
          </ErrorBoundary>
        </div>
      )}
    </div>
  )
}
