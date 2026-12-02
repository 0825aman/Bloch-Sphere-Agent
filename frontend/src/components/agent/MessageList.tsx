/**
 * MessageList — renders conversation turns, collapsible tool cards,
 * loading indicator, and quick-prompt starter suggestions.
 */

import { useEffect, useRef } from 'react'
import type { AgentMessage } from '../../types/agent'
import MessageBubble from './MessageBubble'
import ToolCallCard from './ToolCallCard'

interface Props {
  messages: AgentMessage[]
  isLoading: boolean
  isLoadingHistory: boolean
  hasCircuit: boolean
  onQuickPrompt: (prompt: string) => void
}

const STARTER_PROMPTS = [
  'What does my current circuit do?',
  'What are the measurement probabilities?',
  'Is my circuit entangled?',
  'Explain what the Hadamard gate does',
]

export default function MessageList({
  messages,
  isLoading,
  isLoadingHistory,
  hasCircuit,
  onQuickPrompt,
}: Props) {
  const bottomRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView?.({ behavior: 'smooth' })
  }, [messages.length, isLoading])

  if (!hasCircuit) {
    return (
      <div className="flex-1 flex items-center justify-center px-4 text-xs text-ql-text-muted">
        Create or load a circuit to start asking the AI assistant questions.
      </div>
    )
  }

  if (isLoadingHistory) {
    return (
      <div className="flex-1 flex items-center justify-center px-4 text-xs text-ql-text-muted">
        Loading conversation history…
      </div>
    )
  }

  if (messages.length === 0 && !isLoading) {
    return (
      <div className="flex-1 overflow-y-auto px-3 py-2 flex flex-col justify-center gap-2">
        <p className="text-[11px] text-ql-text-muted">
          Ask about your circuit structure, probabilities, entanglement, Bloch vectors, or quantum gates:
        </p>
        <div className="flex flex-wrap gap-1.5">
          {STARTER_PROMPTS.map((prompt) => (
            <button
              key={prompt}
              type="button"
              onClick={() => onQuickPrompt(prompt)}
              className="px-2 py-1 rounded text-[11px] bg-ql-surface-2 border border-ql-border
                         text-ql-text-muted hover:text-ql-accent hover:border-ql-accent/50 transition-colors"
            >
              {prompt}
            </button>
          ))}
        </div>
      </div>
    )
  }

  return (
    <div className="flex-1 overflow-y-auto px-3 py-2 space-y-2">
      {messages.map((msg) =>
        msg.role === 'tool' ? (
          <ToolCallCard key={msg.id} message={msg} />
        ) : (
          <MessageBubble key={msg.id} message={msg} />
        ),
      )}

      {isLoading && (
        <div className="flex justify-start">
          <div className="rounded-md px-3 py-1.5 text-xs bg-ql-surface-2 border border-ql-border text-ql-text-muted animate-pulse">
            Analyzing circuit &amp; simulation state…
          </div>
        </div>
      )}

      <div ref={bottomRef} />
    </div>
  )
}
