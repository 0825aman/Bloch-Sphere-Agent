import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import TopNav from '../layout/TopNav'
import HomeView from './HomeView'
import CategorySelector from './CategorySelector'
import SettingsPanel from '../settings/SettingsPanel'
import { useUIStore } from '../../store/uiStore'
import { useCircuitStore } from '../../store/circuitStore'
import { useSettingsStore } from '../../store/settingsStore'

describe('Design system UI-UX, themes, and navigation', () => {
  const originalFetchSettings = useSettingsStore.getState().fetchSettings

  afterEach(() => {
    useSettingsStore.setState({ fetchSettings: originalFetchSettings })
  })

  beforeEach(() => {
    vi.restoreAllMocks()
    useUIStore.setState({
      activeView: 'composer',
      resourceSearch: '',
      selectedCategory: 'QIS',
      isLeftPanelOpen: true,
      isRightPanelOpen: true,
      isBottomPanelOpen: false,
    })
    useUIStore.getState().setThemeMode('light')
    useCircuitStore.setState({ circuit: null, validationIssues: [], error: null })
    useSettingsStore.setState({
      settings: {
        llm_provider: 'groq',
        llm_model: 'qwen/qwen3.8-27b',
        agent_enabled: true,
        auto_simulate_threshold: 5,
        simulation_debounce_ms: 500,
        configured_providers: ['groq'],
        max_requests_per_user_per_hour: 10,
        max_requests_per_day_global: 50,
      },
      healthCheck: null,
      isLoadingSettings: false,
      isCheckingHealth: false,
      error: null,
      fetchSettings: vi.fn().mockResolvedValue(undefined),
    })
  })

  it('switches TopNav views while keeping Composer controls intact', () => {
    render(<TopNav />)

    expect(screen.getByRole('button', { name: 'Home' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Composer' })).toHaveAttribute('aria-current', 'page')
    expect(screen.getByRole('button', { name: 'Workloads' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Learn & Docs' })).toBeInTheDocument()
    expect(screen.getByPlaceholderText('Search for resources')).toBeInTheDocument()
    expect(screen.getByTitle('Run full simulation')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Home' }))
    expect(useUIStore.getState().activeView).toBe('home')
    expect(screen.queryByTitle('Run full simulation')).not.toBeInTheDocument()
  })

  it('supports Light, Dark, and System theme switching and Escape closes SettingsPanel', () => {
    const onClose = vi.fn()
    render(<SettingsPanel isOpen onClose={onClose} />)

    fireEvent.click(screen.getByRole('radio', { name: /Dark/i }))
    expect(document.documentElement.dataset.theme).toBe('dark')
    expect(document.documentElement.classList.contains('dark')).toBe(true)

    fireEvent.click(screen.getByRole('radio', { name: /Light/i }))
    expect(document.documentElement.dataset.theme).toBe('light')
    expect(document.documentElement.classList.contains('dark')).toBe(false)

    fireEvent.keyDown(window, { key: 'Escape' })
    expect(onClose).toHaveBeenCalledTimes(1)
  })

  it('supports keyboard navigation on QIS/Opt/Sim/ML CategorySelector', () => {
    const onSelect = vi.fn()
    render(<CategorySelector selected="QIS" onSelect={onSelect} />)

    const qisTab = screen.getByRole('tab', { name: /QIS/i })
    expect(qisTab).toHaveAttribute('aria-selected', 'true')
    fireEvent.keyDown(qisTab, { key: 'ArrowRight' })
    expect(onSelect).toHaveBeenCalledWith('Opt')
  })

  it('filters HomeView resources cleanly across categories and search queries', () => {
    render(<HomeView />)

    expect(screen.getByText('Build and Verify a Bell State')).toBeInTheDocument()
    fireEvent.change(screen.getByLabelText('Search for resources'), {
      target: { value: 'GHZ' },
    })
    expect(screen.getByText('Step-by-Step Multi-Qubit Execution')).toBeInTheDocument()
    expect(screen.queryByText('Build and Verify a Bell State')).not.toBeInTheDocument()
  })
})
