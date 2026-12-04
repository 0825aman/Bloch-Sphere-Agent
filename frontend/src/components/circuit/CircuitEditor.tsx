// CircuitEditor — React Flow quantum circuit canvas
// Converts Circuit data model → React Flow nodes + edges
// Handles drag-and-drop from GateLibrary, column snapping, keyboard delete

import { useCallback, useEffect, useRef } from 'react'
import {
  ReactFlow,
  Background,
  Panel,
  useNodesState,
  useEdgesState,
  useReactFlow,
  useViewport,
  type Node,
  type Edge,
  type NodeTypes,
  type EdgeTypes,
  BackgroundVariant,
} from '@xyflow/react'
import '@xyflow/react/dist/style.css'

import { useCircuitStore } from '../../store/circuitStore'
import { useUIStore } from '../../store/uiStore'
import type { Circuit, GateTypeName } from '../../types/circuit'
import GateNode from './GateNode'
import QubitLane, { LANE_HEIGHT, COLUMN_WIDTH } from './QubitLane'
import MeasurementNode from './MeasurementNode'
import ControlEdge from './ControlEdge'
import EmptyCircuitPrompt from './EmptyCircuitPrompt'

// ── Constants ─────────────────────────────────────────────────────────────────

const LANE_X_OFFSET = 20   // left margin for qubit labels
const GATE_Y_OFFSET = 20   // vertical center offset within lane (40px gate on 80px lane)
const WIRE_Y_OFFSET = 40   // center of lane for wire

// ── Node / Edge type registry ──────────────────────────────────────────────

const nodeTypes: NodeTypes = {
  qubitLane: QubitLane as any,
  gate: GateNode as any,
  measurement: MeasurementNode as any,
}

const edgeTypes: EdgeTypes = {
  controlEdge: ControlEdge as any,
}

// ── Circuit → React Flow converter ────────────────────────────────────────────

function circuitToFlow(circuit: Circuit): { nodes: Node[]; edges: Edge[] } {
  const nodes: Node[] = []
  const edges: Edge[] = []

  const totalSteps = circuit.gates.reduce((max, g) => Math.max(max, g.step + 1), 3)

  // 1. Qubit lane nodes
  circuit.qubits.forEach((qubit, i) => {
    nodes.push({
      id: `lane-${qubit.id}`,
      type: 'qubitLane',
      position: { x: LANE_X_OFFSET, y: i * LANE_HEIGHT },
      data: { qubit, totalSteps } as Record<string, unknown>,
      draggable: false,
      selectable: false,
      style: { width: totalSteps * COLUMN_WIDTH + 300, height: LANE_HEIGHT },
    })
  })

  // 2. Gate nodes
  circuit.gates.forEach((gate) => {
    const qubitIndex = circuit.qubits.findIndex((q) => q.id === gate.targets[0])
    if (qubitIndex === -1) return

    const x = LANE_X_OFFSET + 80 + gate.step * COLUMN_WIDTH  // 80px for label area
    const y = qubitIndex * LANE_HEIGHT + GATE_Y_OFFSET

    const nodeType = gate.type === 'Measure' ? 'measurement' : 'gate'

    nodes.push({
      id: `gate-${gate.id}`,
      type: nodeType,
      position: { x, y },
      data: { gate } as Record<string, unknown>,
      draggable: true,
      style: { width: 40, height: 40 },
    })

    // 3. Control edges for CNOT / CZ / CCX
    if (gate.controls.length > 0) {
      gate.controls.forEach((controlId, cidx) => {
        const controlIndex = circuit.qubits.findIndex((q) => q.id === controlId)
        if (controlIndex === -1) return

        edges.push({
          id: `ctrl-${gate.id}-${cidx}`,
          type: 'controlEdge',
          source: `lane-${controlId}`,
          target: `gate-${gate.id}`,
          sourceHandle: null,
          targetHandle: null,
          data: {
            controlX: x + 20,          // center of gate column
            controlY: controlIndex * LANE_HEIGHT + WIRE_Y_OFFSET,
            targetX: x + 20,
            targetY: qubitIndex * LANE_HEIGHT + WIRE_Y_OFFSET,
          },
        })
      })
    }
  })

  return { nodes, edges }
}

// ── Main component ────────────────────────────────────────────────────────────

export function ComposerZoomControls() {
  const { zoomIn, zoomOut, zoomTo, fitView } = useReactFlow()
  const { zoom } = useViewport()
  const pct = Math.round(zoom * 100)

  return (
    <div
      role="toolbar"
      aria-label="Circuit canvas magnification controls"
      className="inline-flex items-center rounded-md border border-ql-border bg-ql-surface/95 backdrop-blur-sm text-ql-text overflow-hidden select-none"
      style={{ boxShadow: 'var(--shadow-popover)' }}
    >
      <button
        type="button"
        onClick={() => zoomOut({ duration: 150 })}
        disabled={zoom <= 0.31}
        title="Zoom out"
        aria-label="Zoom out"
        className="w-8 h-8 flex items-center justify-center text-sm font-medium hover:bg-ql-surface-2 hover:text-ql-accent disabled:opacity-35 disabled:cursor-not-allowed transition-colors border-r border-ql-border"
      >
        −
      </button>
      <button
        type="button"
        onClick={() => zoomTo(1, { duration: 150 })}
        title="Reset zoom to 100%"
        aria-label={`Current zoom ${pct}%, click to reset to 100%`}
        className="px-2.5 h-8 flex items-center justify-center font-mono text-[11px] font-medium tabular-nums hover:bg-ql-surface-2 hover:text-ql-accent transition-colors border-r border-ql-border min-w-[3.25rem]"
      >
        {pct}%
      </button>
      <button
        type="button"
        onClick={() => zoomIn({ duration: 150 })}
        disabled={zoom >= 1.99}
        title="Zoom in"
        aria-label="Zoom in"
        className="w-8 h-8 flex items-center justify-center text-sm font-medium hover:bg-ql-surface-2 hover:text-ql-accent disabled:opacity-35 disabled:cursor-not-allowed transition-colors border-r border-ql-border"
      >
        +
      </button>
      <button
        type="button"
        onClick={() => fitView({ padding: 0.2, duration: 200 })}
        title="Fit circuit to view"
        aria-label="Fit circuit to view"
        className="px-2.5 h-8 flex items-center justify-center gap-1.5 text-[11px] font-medium hover:bg-ql-surface-2 hover:text-ql-accent transition-colors"
      >
        <svg
          width="13"
          height="13"
          viewBox="0 0 16 16"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.5"
          aria-hidden="true"
        >
          <path
            d="M2 6V2h4M10 2h4v4M14 10v4h-4M6 14H2v-4"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
        <span>Fit</span>
      </button>
    </div>
  )
}

export default function CircuitEditor() {
  const circuit = useCircuitStore((s) => s.circuit)
  const addGate = useCircuitStore((s) => s.addGate)
  const moveGate = useCircuitStore((s) => s.moveGate)
  const { setDraggingGate, selectGate, resolvedTheme } = useUIStore()

  const [nodes, setNodes, onNodesChange] = useNodesState<Node>([])
  const [edges, setEdges, onEdgesChange] = useEdgesState<Edge>([])

  const reactFlowWrapper = useRef<HTMLDivElement>(null)

  // Sync circuit → React Flow nodes/edges whenever circuit changes
  useEffect(() => {
    if (!circuit) {
      setNodes([])
      setEdges([])
      return
    }
    const { nodes: n, edges: e } = circuitToFlow(circuit)
    setNodes(n)
    setEdges(e)
  }, [circuit, setNodes, setEdges])

  // ── Drag and drop from GateLibrary ────────────────────────────────────────

  const onDragOver = useCallback((event: React.DragEvent) => {
    event.preventDefault()
    event.dataTransfer.dropEffect = 'copy'
  }, [])

  const onDrop = useCallback(
    (event: React.DragEvent) => {
      event.preventDefault()
      if (!circuit || !reactFlowWrapper.current) return

      const gateType = event.dataTransfer.getData('application/qubitlab-gate') as GateTypeName
      if (!gateType) return

      const wrapperRect = reactFlowWrapper.current.getBoundingClientRect()
      const dropX = event.clientX - wrapperRect.left
      const dropY = event.clientY - wrapperRect.top

      // Convert pixel position to circuit coordinates
      const step = Math.max(0, Math.floor((dropX - LANE_X_OFFSET - 80) / COLUMN_WIDTH))
      const qubitIndex = Math.max(0, Math.min(
        circuit.qubits.length - 1,
        Math.floor(dropY / LANE_HEIGHT),
      ))

      const targetQubit = circuit.qubits[qubitIndex]
      if (!targetQubit) return

      // For controlled gates, need a control qubit — default to qubit above/below
      let controlQubitId: string | undefined
      const needsControl = ['CNOT', 'CZ', 'CCX'].includes(gateType)
      if (needsControl) {
        const controlIndex = qubitIndex === 0 ? 1 : qubitIndex - 1
        controlQubitId = circuit.qubits[controlIndex]?.id
        if (!controlQubitId || controlQubitId === targetQubit.id) {
          // Not enough qubits for a controlled gate — skip silently
          return
        }
      }

      addGate(gateType, targetQubit.id, step, controlQubitId).catch(() => {})
      setDraggingGate(null)
    },
    [circuit, addGate, setDraggingGate],
  )

  // ── Gate drag (move existing gate) ────────────────────────────────────────

  const onNodeDragStop = useCallback(
    (_event: unknown, node: Node) => {
      if (!circuit || !node.id.startsWith('gate-')) return

      const gateId = node.id.replace('gate-', '')
      const gate = circuit.gates.find((g) => g.id === gateId)
      if (!gate) return

      // Snap to column grid
      const rawX = node.position.x - LANE_X_OFFSET - 80
      const newStep = Math.max(0, Math.round(rawX / COLUMN_WIDTH))

      // Determine row (qubit) from Y position
      const qubitIndex = Math.max(0, Math.min(
        circuit.qubits.length - 1,
        Math.round((node.position.y - GATE_Y_OFFSET) / LANE_HEIGHT),
      ))
      const newTargetQubitId = circuit.qubits[qubitIndex]?.id ?? gate.targets[0]

      // Only fire mutation if position actually changed
      if (newStep !== gate.step || newTargetQubitId !== gate.targets[0]) {
        moveGate(gateId, newStep, newTargetQubitId).catch(() => {})
      } else {
        // Snap node back to exact grid position
        const { nodes: n } = circuitToFlow(circuit)
        setNodes(n)
      }
    },
    [circuit, moveGate, setNodes],
  )

  // ── Keyboard delete ────────────────────────────────────────────────────────

  // Handled via GateNode's delete button — no additional keyboard handler needed
  // (React Flow handles its own keyboard events for selected nodes via Delete key)

  const onPaneClick = useCallback(() => {
    selectGate(null)
  }, [selectGate])

  if (!circuit) {
    return (
      <div data-tour="circuit-canvas" className="w-full h-full">
        <EmptyCircuitPrompt />
      </div>
    )
  }

  return (
    <div
      ref={reactFlowWrapper}
      data-tour="circuit-canvas"
      className="w-full h-full"
      onDragOver={onDragOver}
      onDrop={onDrop}
    >
      <ReactFlow
        nodes={nodes}
        edges={edges}
        onNodesChange={onNodesChange}
        onEdgesChange={onEdgesChange}
        onNodeDragStop={onNodeDragStop}
        onPaneClick={onPaneClick}
        nodeTypes={nodeTypes}
        edgeTypes={edgeTypes}
        fitView
        fitViewOptions={{ padding: 0.2 }}
        minZoom={0.3}
        maxZoom={2}
        proOptions={{ hideAttribution: true }}
        style={{ background: 'transparent' }}
      >
        <Background
          variant={BackgroundVariant.Dots}
          gap={COLUMN_WIDTH}
          size={1}
          color={resolvedTheme === 'dark' ? '#393939' : '#d1d5db'}
        />
        <Panel position="bottom-right" style={{ margin: 12 }}>
          <ComposerZoomControls />
        </Panel>
      </ReactFlow>
    </div>
  )
}
