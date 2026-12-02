/**
 * ToolCallCard — collapsible tool execution activity card rendered in AgentChat.
 */

import { useState } from 'react'
import type { AgentMessage } from '../../types/agent'

interface Props {
  message: AgentMessage
}

function formatPayload(value: unknown): string {
  if (value === null || value === undefined) return '—'
  if (typeof value === 'string') return value
  try {
    return JSON.stringify(value, null, 2)
  } catch {
    return String(value)
  }
}

function hasToolError(output: unknown): boolean {
  if (!output) return false
  if (typeof output === 'object' && output !== null && 'error' in output) return true
  if (typeof output === 'string' && output.includes('"error"')) return true
  return false
}

export default function ToolCallCard({ message }: Props) {
  const [isExpanded, setIsExpanded] = useState(false)
  const isError = hasToolError(message.tool_output)

  return (
    <div className="ml-2 border border-ql-border bg-ql-bg/80 rounded text-[11px] overflow-hidden">
      <button
        type="button"
        onClick={() => setIsExpanded((prev) => !prev)}
        className="flex items-center gap-2 w-full px-2.5 py-1 text-left hover:bg-ql-surface-2/60 transition-colors"
        aria-expanded={isExpanded}
      >
        <span className={isError ? 'text-ql-red font-bold' : 'text-ql-green font-bold'}>
          {isError ? '✕' : '✓'}
        </span>
        <span className="font-mono text-ql-accent font-medium shrink-0">
          {message.tool_name ?? 'tool'}
        </span>
        {message.content && (
          <span className="text-ql-text-muted truncate flex-1">{message.content}</span>
        )}
        <span className="text-ql-text-muted/70 text-[10px] shrink-0">
          {isExpanded ? '▼' : '▶'}
        </span>
      </button>

      {isExpanded && (
        <div className="border-t border-ql-border px-2.5 py-2 space-y-1.5 bg-ql-surface/60 font-mono text-[10px]">
          {message.tool_input !== undefined && message.tool_input !== null && (
            <div>
              <div className="text-ql-text-muted uppercase text-[9px] mb-0.5">Input</div>
              <pre className="text-ql-text whitespace-pre-wrap break-words bg-ql-bg p-1.5 rounded border border-ql-border/60">
                {formatPayload(message.tool_input)}
              </pre>
            </div>
          )}
          {message.tool_output !== undefined && message.tool_output !== null && (
            <div>
              <div className="text-ql-text-muted uppercase text-[9px] mb-0.5">Output</div>
              <pre className="text-ql-text whitespace-pre-wrap break-words bg-ql-bg p-1.5 rounded border border-ql-border/60 max-h-36 overflow-auto">
                {formatPayload(message.tool_output)}
              </pre>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
