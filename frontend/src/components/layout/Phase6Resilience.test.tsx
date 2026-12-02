import { describe, it, expect, beforeEach, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import ErrorBoundary from './ErrorBoundary'
import BottomPanel from './BottomPanel'
import AgentChat from '../agent/AgentChat'
import SimulationStatusBadge from '../simulation/SimulationStatusBadge'
import { apiUrl, wsUrl } from '../../api/base'
import { useUIStore } from '../../store/uiStore'
import { useCircuitStore } from '../../store/circuitStore'
import { useMultiSimStore } from '../../store/multiSimStore'
import { useAgentStore } from '../../store/agentStore'
import { useSettingsStore } from '../../store/settingsStore'
import * as agentApi from '../../api/agentApi'

function CrashOnce({ shouldCrash }: { shouldCrash: boolean }) {
  if (shouldCrash) {
    throw new Error('Simulated WebGL failure')
  }
  return <div>Recovered Content</div>
}

describe('Phase 6 Frontend Resilience, Accessibility & URL Resolution', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    useUIStore.setState({ isBottomPanelOpen: true })
    useCircuitStore.setState({ circuit: null, validationIssues: [] })
    useMultiSimStore.setState({ status: 'idle', error: null })
    useAgentStore.getState().reset()
    useSettingsStore.setState({ settings: null, healthCheck: null })
  })

  it('isolates rendering failures in ErrorBoundary and supports recovery', () => {
    let crash = true
    const { rerender } = render(
      <ErrorBoundary fallbackTitle="Panel Crash Guard">
        <CrashOnce shouldCrash={crash} />
      </ErrorBoundary>,
    )

    expect(screen.getByRole('alert')).toBeInTheDocument()
    expect(screen.getByText('Panel Crash Guard')).toBeInTheDocument()
    expect(screen.getByText('Simulated WebGL failure')).toBeInTheDocument()

    crash = false
    rerender(
      <ErrorBoundary fallbackTitle="Panel Crash Guard">
        <CrashOnce shouldCrash={crash} />
      </ErrorBoundary>,
    )
    fireEvent.click(screen.getByRole('button', { name: 'Recover View' }))
    expect(screen.getByText('Recovered Content')).toBeInTheDocument()
  })

  it('exposes accessible ARIA tablist and lazy-loads secondary panels in BottomPanel', async () => {
    render(<BottomPanel />)
    const tablist = screen.getByRole('tablist', {
      name: 'Workspace Inspector and Agent Tabs',
    })
    expect(tablist).toBeInTheDocument()

    const inspectorTab = screen.getByRole('tab', { name: 'State Inspector' })
    expect(inspectorTab).toHaveAttribute('aria-selected', 'true')

    const exportTab = screen.getByRole('tab', { name: 'Export' })
    fireEvent.click(exportTab)
    expect(exportTab).toHaveAttribute('aria-selected', 'true')
    expect(await screen.findByText(/Load a circuit to export OpenQASM/i)).toBeInTheDocument()
  })

  it('displays non-blocking AI disabled notice in AgentChat and detailed simulation error badge', () => {
    vi.spyOn(agentApi, 'getAgentHistory').mockResolvedValue({
      circuit_id: 'c1',
      thread_id: 'circuit_c1',
      messages: [],
    })
    useSettingsStore.setState({
      settings: {
        llm_provider: 'groq',
        llm_model: 'qwen/qwen3.8-27b',
        agent_enabled: false,
        auto_simulate_threshold: 5,
        simulation_debounce_ms: 500,
        configured_providers: [],
        max_requests_per_user_per_hour: 10,
        max_requests_per_day_global: 50,
      },
    })
    render(<AgentChat />)
    expect(screen.getByRole('status')).toHaveTextContent(
      /circuit editor, simulator, and exports continue to operate normally/i,
    )

    useMultiSimStore.setState({
      status: 'failed',
      error: 'Simulation exceeded the 15.0s execution time limit.',
    })
    render(<SimulationStatusBadge />)
    expect(screen.getByText(/Simulation exceeded the 15\.0s/i)).toBeInTheDocument()
  })

  it('resolves same-origin REST and WebSocket URLs by default', () => {
    expect(apiUrl('/api/v1/circuit')).toBe('/api/v1/circuit')
    expect(wsUrl('/api/v1/simulation/ws/abc')).toMatch(/^wss?:\/\/.*\/api\/v1\/simulation\/ws\/abc$/)
  })
})
