// WorkspaceLayout — multi-view enterprise shell wrapping QubitLab Composer + platform views
// Phase 3: keeps useAutoSimulation + useSimulationWebSocket live across view switches.
// Design system update: syncs OS prefers-color-scheme when themeMode === 'system'.

import { Suspense, lazy, useEffect } from 'react'
import TopNav from './TopNav'
import ErrorBoundary from './ErrorBoundary'
import ResizablePanels from './ResizablePanels'
import BottomPanel from './BottomPanel'
import LeftPanelContents from './LeftPanelContents'
import RightPanelContents from './RightPanelContents'
import CircuitEditor from '../circuit/CircuitEditor'

const HomeView = lazy(() => import('../views/HomeView'))
const WorkloadsView = lazy(() => import('../views/WorkloadsView'))
const LearnDocsView = lazy(() => import('../views/LearnDocsView'))
import { useAutoSimulation } from '../../hooks/useAutoSimulation'
import { useSimulationWebSocket } from '../../hooks/useSimulationWebSocket'
import { useCircuitStore } from '../../store/circuitStore'
import { useMultiSimStore } from '../../store/multiSimStore'
import { useAgentStore } from '../../store/agentStore'
import { useUIStore } from '../../store/uiStore'
import { ensureSession } from '../../api/agentApi'

function SimulationEffects() {
  const { circuit } = useCircuitStore()
  const { loadLatestResult } = useMultiSimStore()
  const loadPhase5State = useAgentStore((s) => s.loadPhase5State)

  // Ensure stateful HttpOnly session cookie exists for unified ownership checks
  useEffect(() => {
    ensureSession().catch(() => {})
  }, [])

  // Mount auto-simulation (debounced, ≤5 qubits only)
  useAutoSimulation()

  // Mount WebSocket connection for real-time simulation, circuit, activity & approval events
  useSimulationWebSocket(circuit?.circuit_id ?? null)

  // Load latest simulation evidence + Phase 5 agent timeline/approvals when circuit changes
  useEffect(() => {
    if (circuit?.circuit_id) {
      loadLatestResult(circuit.circuit_id).catch(() => {})
      loadPhase5State(circuit.circuit_id).catch(() => {})
    }
  }, [circuit?.circuit_id]) // eslint-disable-line react-hooks/exhaustive-deps

  return null
}

export default function WorkspaceLayout() {
  const activeView = useUIStore((s) => s.activeView)
  const syncSystemTheme = useUIStore((s) => s.syncSystemTheme)

  // Sync 'system' theme automatically when OS color-scheme changes (design.md §9)
  useEffect(() => {
    syncSystemTheme()
    if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') {
      return
    }
    const mq = window.matchMedia('(prefers-color-scheme: dark)')
    const onChange = () => syncSystemTheme()
    mq.addEventListener('change', onChange)
    return () => mq.removeEventListener('change', onChange)
  }, [syncSystemTheme])

  return (
    <div className="w-full h-screen bg-ql-bg text-ql-text flex flex-col overflow-hidden">
      <TopNav />

      {/* Live simulation hooks stay active regardless of current workspace tab */}
      <SimulationEffects />

      {activeView === 'composer' && (
        <>
          <ResizablePanels
            left={
              <ErrorBoundary fallbackTitle="Gate Palette Unavailable">
                <LeftPanelContents />
              </ErrorBoundary>
            }
            center={
              <ErrorBoundary fallbackTitle="Circuit Canvas Error">
                <CircuitEditor />
              </ErrorBoundary>
            }
            right={
              <ErrorBoundary fallbackTitle="Inspector & Bloch View Error">
                <RightPanelContents />
              </ErrorBoundary>
            }
          />
          <ErrorBoundary fallbackTitle="Bottom Drawer Error">
            <BottomPanel />
          </ErrorBoundary>
        </>
      )}

      {activeView !== 'composer' && (
        <ErrorBoundary fallbackTitle="Platform View Error">
          <Suspense
            fallback={
              <div className="flex-1 flex items-center justify-center text-xs text-ql-text-muted">
                Loading workspace view…
              </div>
            }
          >
            {activeView === 'home' && <HomeView />}
            {activeView === 'workloads' && <WorkloadsView />}
            {activeView === 'learn' && <LearnDocsView />}
          </Suspense>
        </ErrorBoundary>
      )}
    </div>
  )
}
