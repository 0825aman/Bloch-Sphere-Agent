/**
 * AgentInputBar — message input and Send action with 2,000-character limit.
 */

import { useState, type FormEvent, type KeyboardEvent } from 'react'

const MAX_LENGTH = 2000

interface Props {
  disabled: boolean
  isLoading: boolean
  onSend: (message: string) => void
}

export default function AgentInputBar({ disabled, isLoading, onSend }: Props) {
  const [text, setText] = useState('')

  const submit = () => {
    const trimmed = text.trim()
    if (!trimmed || disabled || isLoading) return
    onSend(trimmed)
    setText('')
  }

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault()
    submit()
  }

  const handleKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      submit()
    }
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="flex items-center gap-2 px-3 py-2 border-t border-ql-border bg-ql-surface shrink-0"
    >
      <input
        type="text"
        value={text}
        maxLength={MAX_LENGTH}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={handleKeyDown}
        disabled={disabled || isLoading}
        placeholder={
          disabled
            ? 'Load a circuit to chat with the AI agent…'
            : 'Ask about your circuit, Bloch vector, probabilities, or gates…'
        }
        className="flex-1 px-2.5 py-1 rounded bg-ql-bg border border-ql-border text-xs text-ql-text
                   placeholder:text-ql-text-muted/60 focus:outline-none focus:border-ql-accent
                   disabled:opacity-50"
        aria-label="Ask AI agent"
      />

      {text.length > MAX_LENGTH - 200 && (
        <span className="text-[10px] font-mono text-ql-yellow shrink-0">
          {text.length}/{MAX_LENGTH}
        </span>
      )}

      <button
        type="submit"
        disabled={disabled || isLoading || !text.trim()}
        className="nav-btn-primary shrink-0"
      >
        {isLoading ? 'Sending…' : 'Send ▶'}
      </button>
    </form>
  )
}
