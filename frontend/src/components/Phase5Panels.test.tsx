import { describe, it, expect, beforeEach, vi } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import AgentChat from './agent/AgentChat'
import AgentActivityPanel from './agent/AgentActivityPanel'
import SourceTracePanel from './agent/SourceTracePanel'
import CircuitHistoryPanel from './circuit/CircuitHistoryPanel'
import ExportPanel from './circuit/ExportPanel'
import QuantumStateInspector from './inspector/QuantumStateInspector'
import { useCircuitStore } from '../store/circuitStore'
import { useAgentStore } from '../store/agentStore'
import { useMultiSimStore } from '../store/multiSimStore'
import { useSettingsStore } from '../store/settingsStore'
import * as agentApi from '../api/agentApi'
import * as circuitApi from '../api/circuitApi'
import * as exportApi from '../api/exportApi'
import type { Circuit } from '../types/circuit'
import type { ApprovalRequest } from '../types/agent'

const BASE_CIRCUIT: Circuit = {
  circuit_id: 'c-p5',
  project_id: 'p-1',
  name: 'Phase5 Bell',
  version: 2,
  created_at: '2026-12-02T00:00:00Z',
  updated_at: '2026-12-02T00:00:00Z',
  num_qubits: 2,
  qubits: [
    { id: 'q0', index: 0, label: 'q0', initial_state: '|0>' },
    { id: 'q1', index: 1, label: 'q1', initial_state: '|0>' },
  ],
  gates: [],
  measurements: [],
  metadata: { author: 'user', tags: [], description: '' },
}

const SAMPLE_APPROVAL: ApprovalRequest = {
  approval_id: 'app-1',
  execution_id: 'exec-1',
  circuit_id: 'c-p5',
  project_id: 'p-1',
  operation_type: 'add_gate',
  summary: '+1 gate(s)',
  base_version: 2,
  status: 'pending',
  is_stale: false,
  operations: [{ action: 'add_gate', gate_type: 'H', target_qubit_id: 'q0', step: 0 }],
  proposed_circuit: { ...BASE_CIRCUIT, version: 3 },
  diff: {
    from_version: 2,
    to_version: 2,
    summary: '+1 gate(s)',
    name_changed: null,
    qubit_changes: { added: [], removed: [], reconfigured: [] },
    added_gates: [
      {
        gate_id: 'g-1',
        type: 'H',
        step: 0,
        targets: ['q0'],
        controls: [],
        parameters: {},
      },
    ],
    removed_gates: [],
    modified_gates: [],
    stats: {
      total_changes: 1,
      added_count: 1,
      removed_count: 0,
      modified_count: 0,
      qubit_change_count: 0,
      gate_count_before: 0,
      gate_count_after: 1,
      qubit_count_before: 2,
      qubit_count_after: 2,
    },
  },
  validation: { is_valid: true, errors: [], warnings: [] },
  consequences: ['Places q0 into superposition at step 0.'],
  created_at: '2026-12-02T00:00:01Z',
}

describe('Phase 5 Agentic UI Workflows', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    useCircuitStore.setState({ circuit: BASE_CIRCUIT, validationIssues: [] })
    useAgentStore.getState().reset()
    useMultiSimStore.getState().clearResults()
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
    })
  })

  it('renders pending approval card inline in AgentChat and executes on Approve', async () => {
    vi.spyOn(agentApi, 'getAgentHistory').mockResolvedValue({
      circuit_id: 'c-p5',
      thread_id: 'circuit_c-p5',
      messages: [],
    })
    vi.spyOn(agentApi, 'getAgentActivity').mockResolvedValue({
      circuit_id: 'c-p5',
      total: 0,
      items: [],
    })
    vi.spyOn(agentApi, 'listApprovals').mockResolvedValue({
      circuit_id: 'c-p5',
      current_version: 2,
      items: [],
    })
    vi.spyOn(agentApi, 'listAgentExecutions').mockResolvedValue({
      circuit_id: 'c-p5',
      total: 0,
      items: [],
    })
    const validateSpy = vi.spyOn(circuitApi, 'validateCircuit').mockResolvedValue({
      is_valid: true,
      errors: [],
      warnings: [],
    })
    const approveSpy = vi.spyOn(agentApi, 'approveAction').mockResolvedValue({
      approval: { ...SAMPLE_APPROVAL, status: 'approved', applied_version: 3 },
      circuit: { ...BASE_CIRCUIT, version: 3 },
      simulation: null,
      validation: { is_valid: true, errors: [], warnings: [] },
    })

    useAgentStore.setState({ pendingApprovals: [SAMPLE_APPROVAL] })

    render(<AgentChat />)
    expect(await screen.findByText(/Pending Approval/i)).toBeInTheDocument()
    expect(screen.getByText(/Add H on q0/i)).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: /Approve & Apply/i }))

    await waitFor(() => {
      expect(approveSpy).toHaveBeenCalledWith('app-1', undefined)
      expect(validateSpy).toHaveBeenCalledWith('c-p5')
    })
    expect(useCircuitStore.getState().circuit?.version).toBe(3)
    expect(useAgentStore.getState().pendingApprovals).toHaveLength(0)
  })

  it('disables Approve on stale version mismatch and allows Reject', async () => {
    const rejectSpy = vi.spyOn(agentApi, 'rejectAction').mockResolvedValue({
      approval: { ...SAMPLE_APPROVAL, status: 'rejected' },
      circuit_version: 5,
    })
    vi.spyOn(agentApi, 'getAgentActivity').mockResolvedValue({ circuit_id: 'c-p5', total: 0, items: [] })
    vi.spyOn(agentApi, 'listApprovals').mockResolvedValue({ circuit_id: 'c-p5', current_version: 5, items: [] })
    vi.spyOn(agentApi, 'listAgentExecutions').mockResolvedValue({ circuit_id: 'c-p5', total: 0, items: [] })

    useCircuitStore.setState({ circuit: { ...BASE_CIRCUIT, version: 5 } })
    useAgentStore.setState({ pendingApprovals: [SAMPLE_APPROVAL] })

    render(<AgentActivityPanel />)
    const approveBtn = await screen.findByRole('button', { name: /Approve & Apply/i })
    expect(approveBtn).toBeDisabled()
    expect(screen.getByText(/Circuit version changed/i)).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: /Reject/i }))
    await waitFor(() => expect(rejectSpy).toHaveBeenCalledWith('app-1', undefined))
  })

  it('displays SourceTracePanel executions, nodes, and tool durations', async () => {
    const detail = {
      execution_id: 'exec-42',
      circuit_id: 'c-p5',
      project_id: 'p-1',
      thread_id: 'circuit_c-p5',
      checkpoint_ref: 'circuit_c-p5',
      status: 'completed',
      user_message: 'Check Bell entanglement',
      reasoning_summary: 'Executed workflow nodes: context_assembly -> reasoning -> tools.',
      provider: 'groq',
      model: 'qwen/qwen3.8-27b',
      tokens_used: 120,
      latency_ms: 340,
      circuit_version_start: 2,
      circuit_version_end: 2,
      simulation_id: 'sim-99',
      nodes_visited: ['context_assembly', 'reasoning', 'tools'],
      tool_calls: [
        {
          tool_name: 'get_quantum_state',
          input_summary: 'circuit_id=c-p5',
          output_summary: 'entangled=True',
          status: 'success' as const,
          duration_ms: 14,
        },
      ],
      created_at: '2026-12-02T00:00:00Z',
    }
    vi.spyOn(agentApi, 'getAgentExecutionDetail').mockResolvedValue(detail)
    useAgentStore.setState({ executions: [detail], selectedExecution: detail })

    render(<SourceTracePanel />)
    expect(screen.getByText(/Sanitized Reasoning Summary/i)).toBeInTheDocument()
    expect(screen.getByText('get_quantum_state')).toBeInTheDocument()
    expect(screen.getByText(/14ms/)).toBeInTheDocument()
  })

  it('renders CircuitHistoryPanel semantic diff and non-destructive Restore', async () => {
    vi.spyOn(circuitApi, 'getCircuitVersions').mockResolvedValue({
      circuit_id: 'c-p5',
      current_version: 2,
      total: 1,
      limit: 30,
      offset: 0,
      available_versions: [1, 2],
      items: [
        {
          mutation_id: 'mut-1',
          from_version: 1,
          to_version: 2,
          action: 'AGENT_ADD_GATE',
          actor: 'agent',
          summary: 'Approved agent change: +1 gate(s)',
          diff_summary: '+1 gate(s)',
          added_gates_count: 1,
          removed_gates_count: 0,
          modified_gates_count: 0,
          created_at: '2026-12-02T00:00:00Z',
        },
      ],
    })
    vi.spyOn(circuitApi, 'compareCircuitVersions').mockResolvedValue(SAMPLE_APPROVAL.diff)
    const restoreSpy = vi.spyOn(circuitApi, 'restoreCircuitVersion').mockResolvedValue({
      ...BASE_CIRCUIT,
      version: 3,
    })
    vi.spyOn(circuitApi, 'validateCircuit').mockResolvedValue({
      is_valid: true,
      errors: [],
      warnings: [],
    })

    render(<CircuitHistoryPanel />)
    expect(await screen.findByText(/Added H/i)).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: /Restore v1/i }))

    await waitFor(() => expect(restoreSpy).toHaveBeenCalledWith('c-p5', 1, 2))
  })

  it('renders Density Matrix tab, provenance, and stale warning in QuantumStateInspector', () => {
    useCircuitStore.setState({ circuit: { ...BASE_CIRCUIT, version: 4 } })
    useMultiSimStore.setState({
      currentResult: {
        simulation_id: 'sim-1',
        circuit_id: 'c-p5',
        circuit_version: 2,
        num_qubits: 2,
        statevector: [
          { basis: '|00⟩', amplitude_re: 0.7071, amplitude_im: 0, probability: 0.5 },
          { basis: '|01⟩', amplitude_re: 0, amplitude_im: 0, probability: 0 },
          { basis: '|10⟩', amplitude_re: 0, amplitude_im: 0, probability: 0 },
          { basis: '|11⟩', amplitude_re: 0.7071, amplitude_im: 0, probability: 0.5 },
        ],
        per_qubit: [
          {
            qubit_id: 'q0',
            bloch_vector: { x: 0, y: 0, z: 0 },
            is_mixed: true,
            purity: 0.5,
            theta_deg: 90,
            phi_deg: 0,
            state_label: 'Superposition',
          },
        ],
        entanglement_info: { is_entangled: true, entangled_pairs: [['q0', 'q1']] },
        density_matrix: [
          [{ re: 0.5, im: 0 }, { re: 0, im: 0 }],
          [{ re: 0, im: 0 }, { re: 0.5, im: 0 }],
        ],
        execution_step: null,
        execution_time_ms: 2.4,
        provenance: 'exact_statevector',
        is_stale: true,
        simulated_at: '2026-12-02T00:00:00Z',
      },
    })

    render(<QuantumStateInspector />)
    expect(screen.getByText('exact_statevector')).toBeInTheDocument()
    expect(screen.getByText(/Stale \(v2\)/)).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Density Matrix' }))
    expect(screen.getByText(/2×2 exact/)).toBeInTheDocument()
  })

  it('generates OpenQASM preview with conversion notes in ExportPanel', async () => {
    vi.spyOn(exportApi, 'exportCircuitArtifact').mockResolvedValue({
      format: 'openqasm2',
      filename: 'Phase5_Bell_v2.qasm',
      media_type: 'text/plain',
      content: 'OPENQASM 2.0;\ninclude "qelib1.inc";\nqreg q[2];\nh q[0];\n',
      warnings: ['Prepended state preparation gate for non-|0> qubit.'],
    })

    render(<ExportPanel />)
    fireEvent.click(screen.getByRole('button', { name: /Generate Preview/i }))

    expect(await screen.findByText(/OPENQASM 2\.0/)).toBeInTheDocument()
    expect(screen.getByText(/Prepended state preparation gate/i)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Download Phase5_Bell_v2\.qasm/i })).toBeInTheDocument()
  })
})
