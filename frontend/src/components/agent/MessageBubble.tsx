/**
 * MessageBubble — renders a single user or assistant chat message.
 */

import type { AgentMessage } from '../../types/agent'

interface Props {
  message: AgentMessage
}

export default function MessageBubble({ message }: Props) {
  const isUser = message.role === 'user'

  return (
    <div className={`flex ${isUser ? 'justify-end' : 'justify-start'}`}>
      <div
        className={[
          'max-w-[88%] rounded-md px-3 py-1.5 text-xs leading-relaxed border whitespace-pre-wrap break-words',
          isUser
            ? 'bg-ql-accent/15 border-ql-accent/35 text-ql-text'
            : 'bg-ql-surface-2 border-ql-border text-ql-text',
        ].join(' ')}
      >
        <div className="flex items-center gap-1.5 mb-0.5 text-[10px] font-semibold uppercase tracking-wider">
          <span className={isUser ? 'text-ql-accent' : 'text-ql-purple'}>
            {isUser ? 'You' : 'QubitLab AI'}
          </span>
          {message.is_summary && (
            <span className="text-ql-text-muted font-normal normal-case">(summary)</span>
          )}
        </div>
        <div>{message.content}</div>
      </div>
    </div>
  )
}
