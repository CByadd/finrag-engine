import { useState, useEffect } from 'react'
import { Copy, Check, Sparkles, FileSpreadsheet } from 'lucide-react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { exportAnswerToExcel } from '../exportAnswer'

const THINKING_PHRASES = [
  'Thinking...',
  'Searching financial records...',
  'Analyzing dataset...',
  'Almost there...',
]

function ThinkingIndicator() {
  const [index, setIndex] = useState(0)
  const [fade, setFade] = useState(true)

  useEffect(() => {
    const interval = setInterval(() => {
      setFade(false)
      setTimeout(() => {
        setIndex((prev) => (prev + 1) % THINKING_PHRASES.length)
        setFade(true)
      }, 200)
    }, 2200)

    return () => clearInterval(interval)
  }, [])

  return (
    <div className="thinking-container">
      <div className="thinking-icon-pulse">
        <Sparkles size={14} className="thinking-sparkle" />
      </div>
      <span className={`thinking-text ${fade ? 'fade-in' : 'fade-out'}`}>
        {THINKING_PHRASES[index]}
      </span>
    </div>
  )
}

function CodeBlock({ children, ...props }) {
  const [copied, setCopied] = useState(false)

  let codeString = ''
  let language = ''

  if (children && children.props) {
    const raw = children.props.children
    codeString = Array.isArray(raw) ? raw.join('') : String(raw || '')
    const className = children.props.className || ''
    const match = /language-(\w+)/.exec(className)
    if (match) language = match[1]
  } else {
    codeString = String(children || '')
  }

  function handleCopy() {
    if (!codeString) return
    navigator.clipboard.writeText(codeString)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  return (
    <div className="code-block-wrapper">
      <div className="code-block-header">
        <span className="code-block-lang">{language || 'code'}</span>
        <button className="code-block-copy-btn" onClick={handleCopy} title="Copy code">
          {copied ? <Check size={12} /> : <Copy size={12} />}
          <span>{copied ? 'Copied' : 'Copy'}</span>
        </button>
      </div>
      <pre className="code-block-pre" {...props}>
        {children}
      </pre>
    </div>
  )
}

function TableBlock({ children, ...props }) {
  return (
    <div className="table-wrapper">
      <table {...props}>{children}</table>
    </div>
  )
}

function LinkBlock({ href, children, ...props }) {
  return (
    <a href={href} target="_blank" rel="noopener noreferrer" {...props}>
      {children}
    </a>
  )
}

export default function Message({ role, text, question }) {
  const [copied, setCopied] = useState(false)
  const [exported, setExported] = useState(false)

  function copyText() {
    if (!text) return
    navigator.clipboard.writeText(text)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  function exportExcel() {
    if (!text) return
    exportAnswerToExcel(question, text)
    setExported(true)
    setTimeout(() => setExported(false), 2000)
  }

  const isAssistant = role === 'assistant'

  return (
    <div className={`message-item ${role}`}>
      <div className="message-content">
        <div className="message-role-bar">
          <span className="message-author">{isAssistant ? 'Assistant' : 'You'}</span>
          {isAssistant && text && (
            <div className="message-actions">
              <button className="copy-btn" onClick={copyText} title="Copy response">
                {copied ? <Check size={13} /> : <Copy size={13} />}
              </button>
              <button className="copy-btn" onClick={exportExcel} title="Export as Excel">
                {exported ? <Check size={13} /> : <FileSpreadsheet size={13} />}
              </button>
            </div>
          )}
        </div>

        <div className="message-bubble">
          {text ? (
            isAssistant ? (
              <div className="message-text markdown-body">
                <ReactMarkdown
                  remarkPlugins={[remarkGfm]}
                  components={{
                    pre: CodeBlock,
                    table: TableBlock,
                    a: LinkBlock,
                  }}
                >
                  {text}
                </ReactMarkdown>
              </div>
            ) : (
              <div className="message-text user-text">{text}</div>
            )
          ) : isAssistant ? (
            <ThinkingIndicator />
          ) : null}
        </div>
      </div>
    </div>
  )
}
