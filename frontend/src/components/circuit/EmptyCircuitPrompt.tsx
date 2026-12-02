// EmptyCircuitPrompt — shown when no circuit is loaded
// Allows creating a new circuit or loading an existing one

import { useState } from 'react'
import { useCircuitStore } from '../../store/circuitStore'
import { useUIStore } from '../../store/uiStore'

export default function EmptyCircuitPrompt() {
  const { createCircuit, isLoading } = useCircuitStore()
  const setActiveCircuit = useUIStore((s) => s.setActiveCircuit)
  const [circuitName, setCircuitName] = useState('My Circuit')
  const [numQubits, setNumQubits] = useState(2)

  const handleCreate = async () => {
    try {
      const circuit = await createCircuit(circuitName, numQubits)
      setActiveCircuit(circuit.circuit_id)
    } catch {
      // error shown in TopNav
    }
  }

  return (
    <div className="w-full h-full flex items-center justify-center bg-ql-bg">
      <div className="bg-ql-surface border border-ql-border rounded-lg p-8 w-80 flex flex-col gap-5">
        <div>
          <h2 className="text-ql-text font-semibold text-base mb-1">Create a Circuit</h2>
          <p className="text-ql-text-muted text-xs">
            Start building a quantum circuit or ask the AI agent to create one for you.
          </p>
        </div>

        <div className="flex flex-col gap-3">
          <div>
            <label className="text-xs text-ql-text-muted mb-1 block">Circuit name</label>
            <input
              type="text"
              value={circuitName}
              onChange={(e) => setCircuitName(e.target.value)}
              className="w-full px-3 py-1.5 rounded bg-ql-surface-2 border border-ql-border text-ql-text
                         text-sm focus:outline-none focus:border-ql-accent"
            />
          </div>

          <div>
            <label className="text-xs text-ql-text-muted mb-1 block">
              Qubits: <span className="text-ql-text font-mono">{numQubits}</span>
            </label>
            <input
              type="range"
              min={1}
              max={8}
              value={numQubits}
              onChange={(e) => setNumQubits(Number(e.target.value))}
              className="w-full accent-ql-accent"
            />
          </div>
        </div>

        <button
          className="nav-btn-primary py-2 text-sm font-semibold w-full"
          onClick={handleCreate}
          disabled={isLoading || !circuitName.trim()}
        >
          {isLoading ? 'Creating…' : '+ Create Circuit'}
        </button>
      </div>
    </div>
  )
}
