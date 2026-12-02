/**
 * ExportPanel — Validated OpenQASM 2.0 / 3.0, Circuit JSON, Simulation CSV/JSON,
 * and Structured Execution Report preview & download.
 */

import { useState } from 'react'
import {
  exportCircuitArtifact,
  exportExecutionReport,
  exportSimulationArtifact,
  type ExportPayload,
} from '../../api/exportApi'
import { useCircuitStore } from '../../store/circuitStore'

type ExportChoice =
  | { group: 'circuit'; format: 'openqasm2' | 'openqasm3' | 'json'; label: string }
  | { group: 'simulation'; format: 'json' | 'csv'; label: string }
  | { group: 'report'; format: 'markdown' | 'json'; label: string }

const EXPORT_OPTIONS: ExportChoice[] = [
  { group: 'circuit', format: 'openqasm2', label: 'OpenQASM 2.0' },
  { group: 'circuit', format: 'openqasm3', label: 'OpenQASM 3.0' },
  { group: 'circuit', format: 'json', label: 'Circuit JSON' },
  { group: 'simulation', format: 'csv', label: 'Simulation CSV' },
  { group: 'simulation', format: 'json', label: 'Simulation JSON' },
  { group: 'report', format: 'markdown', label: 'Execution Report (.md)' },
  { group: 'report', format: 'json', label: 'Execution Report (.json)' },
]

export default function ExportPanel() {
  const circuit = useCircuitStore((s) => s.circuit)
  const [selectedIdx, setSelectedIdx] = useState(0)
  const [payload, setPayload] = useState<ExportPayload | null>(null)
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [copied, setCopied] = useState(false)

  if (!circuit) {
    return (
      <div className="flex items-center justify-center h-full text-xs text-ql-text-muted">
        Load a circuit to export OpenQASM, simulation results, or execution reports.
      </div>
    )
  }

  const runExport = async (choice = EXPORT_OPTIONS[selectedIdx]) => {
    setIsLoading(true)
    setError(null)
    setCopied(false)
    try {
      let data: ExportPayload
      if (choice.group === 'circuit') {
        data = await exportCircuitArtifact(circuit.circuit_id, choice.format)
      } else if (choice.group === 'simulation') {
        data = await exportSimulationArtifact(circuit.circuit_id, choice.format)
      } else {
        data = await exportExecutionReport(circuit.circuit_id, choice.format)
      }
      setPayload(data)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Export failed')
      setPayload(null)
    } finally {
      setIsLoading(false)
    }
  }

  const handleDownload = () => {
    if (!payload) return
    const blob = new Blob([payload.content], { type: payload.media_type })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = payload.filename
    a.click()
    URL.revokeObjectURL(url)
  }

  const handleCopy = async () => {
    if (!payload || !navigator.clipboard) return
    await navigator.clipboard.writeText(payload.content).catch(() => {})
    setCopied(true)
    setTimeout(() => setCopied(false), 1800)
  }

  return (
    <div className="flex flex-col h-full bg-ql-bg text-xs overflow-hidden">
      {/* Toolbar */}
      <div className="flex flex-wrap items-center gap-2 px-3 py-1.5 border-b border-ql-border bg-ql-surface shrink-0">
        <span className="font-semibold text-ql-text">Export Format:</span>
        <select
          aria-label="Export format"
          value={selectedIdx}
          onChange={(e) => setSelectedIdx(Number(e.target.value))}
          className="bg-ql-bg border border-ql-border rounded px-2 py-0.5 text-xs text-ql-text"
        >
          {EXPORT_OPTIONS.map((opt, idx) => (
            <option key={`${opt.group}-${opt.format}`} value={idx}>
              {opt.label}
            </option>
          ))}
        </select>

        <button
          type="button"
          disabled={isLoading}
          onClick={() => runExport()}
          className="nav-btn-primary text-[11px] py-0.5 px-2.5"
        >
          {isLoading ? 'Generating…' : 'Generate Preview'}
        </button>

        {payload && (
          <>
            <button type="button" onClick={handleCopy} className="nav-btn text-[11px] py-0.5 px-2">
              {copied ? 'Copied' : 'Copy'}
            </button>
            <button
              type="button"
              onClick={handleDownload}
              className="nav-btn text-[11px] py-0.5 px-2"
            >
              Download {payload.filename}
            </button>
          </>
        )}
      </div>

      {/* Preview & conversion notes */}
      <div className="flex-1 overflow-y-auto p-3 space-y-2">
        {error && (
          <div className="px-2.5 py-1.5 rounded bg-ql-red/10 border border-ql-red/40 text-ql-red text-[11px]">
            {error}
          </div>
        )}

        {payload && payload.warnings.length > 0 && (
          <div className="px-2.5 py-1.5 rounded bg-ql-yellow/10 border border-ql-yellow/40 text-ql-yellow text-[11px] space-y-0.5">
            <div className="font-semibold">Conversion &amp; Provenance Notes</div>
            {payload.warnings.map((w, i) => (
              <div key={i}>• {w}</div>
            ))}
          </div>
        )}

        {payload ? (
          <pre className="p-2.5 rounded border border-ql-border bg-ql-surface font-mono text-[11px] text-ql-text overflow-x-auto whitespace-pre">
            {payload.content}
          </pre>
        ) : (
          !error && (
            <p className="text-[11px] text-ql-text-muted">
              Select an export format and click <strong>Generate Preview</strong> to inspect or download validated OpenQASM 2.0/3.0, Canonical JSON, Simulation CSV/JSON, or Execution Reports.
            </p>
          )
        )}
      </div>
    </div>
  )
}
