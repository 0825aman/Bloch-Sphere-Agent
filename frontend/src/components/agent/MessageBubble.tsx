/**
 * MessageBubble — renders a single user or assistant chat message.
 * Assistant messages use MarkdownContent (GFM tables, headings, code blocks, KaTeX).
 */

import { useState } from 'react'
import type { AgentMessage } from '../../types/agent'
import MarkdownContent from './MarkdownContent'

interface Props {
  message: AgentMessage
}

export default function MessageBubble({ message }: Props) {
  const isUser = message.role === 'user'
  const [copied, setCopied] = useState(false)
  const content = message.content ?? ''

  const handleCopy = () => {
    if (typeof navigator !== 'undefined' && navigator.clipboard?.writeText) {
      navigator.clipboard.writeText(content).catch(() => {})
    }
    setCopied(true)
    setTimeout(() => setCopied(false), 1500)
  }

  return (
    <div className={`flex ${isUser ? 'justify-end' : 'justify-start'}`}>
      <div
        className={[
          'rounded-md border text-xs leading-relaxed break-words',
          isUser
            ? 'max-w-[85%] px-3 py-1.5 whitespace-pre-wrap bg-ql-accent/15 border-ql-accent/35 text-ql-text'
            : 'max-w-[96%] w-full px-3.5 py-2.5 bg-ql-surface-2 border-ql-border text-ql-text',
        ].join(' ')}
      >
        <div className="flex items-center justify-between gap-2 mb-1 text-[10px] font-semibold uppercase tracking-wider">
          <div className="flex items-center gap-1.5">
            <span className={isUser ? 'text-ql-accent' : 'text-ql-purple'}>
              {isUser ? 'You' : 'QubitLab AI'}
            </span>
            {message.is_summary && (
              <span className="text-ql-text-muted font-normal normal-case">(summary)</span>
            )}
          </div>
          {!isUser && content && (
            <button
              type="button"
              onClick={handleCopy}
              className="text-[10px] font-normal normal-case text-ql-text-muted hover:text-ql-accent transition-colors"
              title="Copy response"
            >
              {copied ? 'Copied ✓' : 'Copy'}
            </button>
          )}
        </div>
        {isUser ? <div>{content}</div> : <MarkdownContent content={content} />}
      </div>
    </div>
  )
}
