import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { act, renderHook } from '@testing-library/react'
import { useAutoSimulation } from './useAutoSimulation'
import { useCircuitStore } from '../store/circuitStore'
import { useMultiSimStore } from '../store/multiSimStore'
import type { Circuit } from '../types/circuit'

function makeCircuit(version: number, numQubits = 2): Circuit {
  return {
    circuit_id: 'circ-loop-test',
    project_id: 'proj-1',
    name: 'Test Circuit',
    version,
    created_at: '2026-12-02T00:00:00Z',
    updated_at: '2026-12-02T00:00:00Z',
    num_qubits: numQubits,
    qubits: Array.from({ length: numQubits }, (_, i) => ({
      id: `q${i}`,
      index: i,
      label: `q[${i}]`,
      initial_state: '|0>',
    })),
    gates: [],
    measurements: [],
    metadata: { author: 'user', tags: [], description: '' },
  }
}

describe('useAutoSimulation', () => {
  const originalRunSimulation = useMultiSimStore.getState().runSimulation

  beforeEach(() => {
    vi.useFakeTimers()
    useCircuitStore.setState({ circuit: makeCircuit(1), validationIssues: [] })
    useMultiSimStore.setState({
      isRunning: false,
      status: 'idle',
      error: null,
      currentResult: null,
    })
  })

  afterEach(() => {
    useMultiSimStore.setState({ runSimulation: originalRunSimulation })
    vi.useRealTimers()
  })

  it('triggers once per circuit version even when isRunning toggles true -> false on completion or error', async () => {
    const runSpy = vi.fn(async () => {
      useMultiSimStore.setState({ isRunning: true, status: 'running' })
      useMultiSimStore.setState({ isRunning: false, status: 'failed', error: 'HTTP 500' })
    })
    useMultiSimStore.setState({ runSimulation: runSpy })

    renderHook(() => useAutoSimulation())

    // Wait past multiple 500ms windows; should only fire once for v1.
    await act(async () => {
      await vi.advanceTimersByTimeAsync(2500)
    })

    expect(runSpy).toHaveBeenCalledTimes(1)
    expect(runSpy).toHaveBeenCalledWith('circ-loop-test', 1)

    // Bumping circuit version to v2 triggers once for v2 and then stops.
    act(() => {
      useCircuitStore.setState({ circuit: makeCircuit(2) })
    })
    await act(async () => {
      await vi.advanceTimersByTimeAsync(2500)
    })

    expect(runSpy).toHaveBeenCalledTimes(2)
    expect(runSpy).toHaveBeenLastCalledWith('circ-loop-test', 2)
  })
})
