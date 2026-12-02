import { useEffect, useRef } from 'react'
import { ArrowUpRight } from 'lucide-react'
import Message from './Message'

const SUGGESTIONS = [
  'Which MSMEs generated the highest total revenue in the dataset?',
  'Compare net profit margins and EBITDA growth across the companies.',
  'Which MSMEs have a Debt-to-Equity ratio above 2.0?',
  'Summarize the key credit risk factors and working capital cycles.',
]

export default function ChatWindow({ messages, onSelectPrompt, activeChatTitle }) {
  const bottomRef = useRef(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  return (
    <div className="chat-window-container">
      <div className="chat-header">
        <span className="chat-header-title">{activeChatTitle || 'Chat'}</span>
      </div>

      {messages.length === 0 ? (
        <div className="chat-empty-state">
          <div className="empty-center">
            <h1 className="empty-title">Ask about the MSME dataset</h1>
            <p className="empty-desc">
              Query structured balance sheets, profit & loss tables, or retrieve unstructured disclosures.
            </p>

            <div className="suggestions-list">
              {SUGGESTIONS.map((prompt, idx) => (
                <button
                  key={idx}
                  className="suggestion-pill"
                  onClick={() => onSelectPrompt(prompt)}
                >
                  <span className="suggestion-text">{prompt}</span>
                  <ArrowUpRight size={14} className="suggestion-icon" />
                </button>
              ))}
            </div>
          </div>
        </div>
      ) : (
        <div className="chat-messages-scroll">
          <div className="chat-messages-inner">
            {messages.map((msg, i) => (
              <Message
                key={i}
                role={msg.role}
                text={msg.text}
                isStreaming={msg.role === 'assistant' && !msg.text}
                question={msg.role === 'assistant' ? messages[i - 1]?.text : undefined}
              />
            ))}
            <div ref={bottomRef} className="scroll-anchor" />
          </div>
        </div>
      )}
    </div>
  )
}
