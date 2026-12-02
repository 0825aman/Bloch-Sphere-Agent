/**
 * AgentChat — Phase 4 & Phase 5 context-aware LangGraph AI assistant chat panel.
 *
 * Supports read-only inspection AND staged write proposals guarded by explicit
 * inline human-in-the-loop approval cards, plus safe reasoning summary display.
 */

import { useEffect, useState } from 'react'
import { useAgentStore } from '../../store/agentStore'
import { useCircuitStore } from '../../store/circuitStore'
import { useMultiSimStore } from '../../store/multiSimStore'
import { useSettingsStore } from '../../store/settingsStore'
import { useUIStore } from '../../store/uiStore'
import AgentInputBar from './AgentInputBar'
import ApprovalCard from './ApprovalCard'
import MessageList from './MessageList'

export default function AgentChat() {
  const circuit = useCircuitStore((s) => s.circuit)
  const { selectedGateId, selectedQubitId } = useUIStore()
  const selectedQubitIndex = useMultiSimStore((s) => s.selectedQubitIndex)
  const { settings, fetchSettings } = useSettingsStore()

  const {
    messages,
    isLoading,
    isLoadingHistory,
    error,
    isQuotaExceeded,
    pendingApprovals,
    lastReasoningSummary,
    approvalBusyId,
    approvalError,
    loadHistory,
    sendMessage,
    clearHistory,
    approveProposal,
    rejectProposal,
    clearError,
    clearApprovalError,
  } = useAgentStore()

  const [showSummary, setShowSummary] = useState(false)
  const circuitId = circuit?.circuit_id ?? null

  useEffect(() => {
    if (!settings) {
      fetchSettings().catch(() => {})
    }
  }, [settings, fetchSettings])

  useEffect(() => {
    if (circuitId) {
      loadHistory(circuitId).catch(() => {})
    }
  }, [circuitId, loadHistory])

  const effectiveSelectedQubit =
    selectedQubitId ?? circuit?.qubits[selectedQubitIndex]?.id ?? null

  const handleSend = (text: string) => {
    if (!circuit) return
    sendMessage(circuit.circuit_id, text, {
      circuitVersion: circuit.version,
      selectedQubit: effectiveSelectedQubit,
      selectedGateId,
    }).catch(() => {})
  }

  const handleClear = () => {
    if (!circuit || isLoading) return
    clearHistory(circuit.circuit_id).catch(() => {})
  }

  return (
    <div className="flex flex-col h-full bg-ql-bg overflow-hidden">
      {/* Header strip */}
      <div className="flex items-center justify-between px-3 py-1.5 border-b border-ql-border bg-ql-surface shrink-0">
        <div className="flex items-center gap-2 min-w-0">
          <span className="text-xs font-semibold text-ql-text">AI Agent</span>
          {settings && (
            <span className="text-[10px] font-mono text-ql-text-muted px-1.5 py-0.5 rounded bg-ql-surface-2 border border-ql-border truncate">
              {settings.llm_provider} · {settings.llm_model}
            </span>
          )}
          <span className="text-[10px] text-ql-text-muted/70 hidden sm:inline">
            Approval-guarded assistant
          </span>
          {lastReasoningSummary && (
            <button
              type="button"
              onClick={() => setShowSummary((v) => !v)}
              className="px-1.5 py-0.5 rounded text-[10px] border border-ql-border bg-ql-surface-2 text-ql-accent hover:border-ql-accent"
            >
              {showSummary ? 'Hide Summary' : 'Reasoning Summary'}
            </button>
          )}
        </div>

        <button
          type="button"
          onClick={handleClear}
          disabled={!circuit || isLoading || messages.length === 0}
          className="nav-btn text-[11px] py-0.5 px-2"
          title="Clear conversation history for this circuit"
        >
          Clear
        </button>
      </div>

      {/* Non-blocking notice when server-side AI is disabled */}
      {settings && !settings.agent_enabled && (
        <div
          role="status"
          className="px-3 py-1.5 border-b border-ql-yellow/40 bg-ql-yellow/10 text-[11px] text-ql-yellow shrink-0"
        >
          AI assistance is currently disabled on the server. The circuit editor, simulator, and exports continue to operate normally.
        </div>
      )}

      {/* Sanitized Reasoning Summary Strip */}
      {showSummary && lastReasoningSummary && (
        <div className="px-3 py-1.5 border-b border-ql-border bg-ql-surface-2 text-[11px] text-ql-text-muted shrink-0">
          <strong className="text-ql-text">Reasoning Summary: </strong>
          {lastReasoningSummary}
        </div>
      )}

      {/* Messages + Pending Inline Approvals */}
      <div className="flex-1 min-h-0 flex flex-col overflow-hidden">
        <MessageList
          messages={messages}
          isLoading={isLoading}
          isLoadingHistory={isLoadingHistory}
          hasCircuit={circuit !== null}
          onQuickPrompt={handleSend}
        />

        {pendingApprovals.length > 0 && circuit && (
          <div className="px-3 py-2 border-t border-ql-border bg-ql-surface-2 space-y-2 max-h-48 overflow-y-auto shrink-0">
            <div className="text-[10px] font-semibold uppercase tracking-wider text-ql-yellow">
              Pending Approval ({pendingApprovals.length})
            </div>
            {pendingApprovals.map((app) => (
              <ApprovalCard
                key={app.approval_id}
                approval={app}
                currentCircuitVersion={circuit.version}
                busy={approvalBusyId === app.approval_id}
                onApprove={(id) => approveProposal(id)}
                onReject={(id) => rejectProposal(id)}
                compact
              />
            ))}
          </div>
        )}
      </div>

      {/* Approval / General Error Banners */}
      {approvalError && (
        <div
          role="alert"
          className="flex items-center justify-between gap-2 px-3 py-1.5 text-[11px] border-t bg-ql-red/10 border-ql-red/40 text-ql-red"
        >
          <span className="truncate">{approvalError}</span>
          <button
            type="button"
            onClick={clearApprovalError}
            className="text-[10px] underline shrink-0 hover:opacity-80"
          >
            Dismiss
          </button>
        </div>
      )}

      {error && (
        <div
          role="alert"
          className={`flex items-center justify-between gap-2 px-3 py-1.5 text-[11px] border-t ${
            isQuotaExceeded
              ? 'bg-ql-yellow/10 border-ql-yellow/40 text-ql-yellow'
              : 'bg-ql-red/10 border-ql-red/40 text-ql-red'
          }`}
        >
          <span className="truncate" title={error}>
            {error}
          </span>
          <button
            type="button"
            onClick={clearError}
            className="text-[10px] underline shrink-0 hover:opacity-80"
          >
            Dismiss
          </button>
        </div>
      )}

      <AgentInputBar disabled={!circuit} isLoading={isLoading} onSend={handleSend} />
    </div>
  )
}
