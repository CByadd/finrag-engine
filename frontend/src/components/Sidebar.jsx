import { useState, useEffect } from 'react'
import {
  MessageSquare,
  Upload,
  Plus,
  Trash2,
  Layers
} from 'lucide-react'

const HEALTH_URL = 'http://localhost:8000/health'

export default function Sidebar({
  activePage,
  onNavigate,
  chats,
  activeId,
  onSelect,
  onNewChat,
  onDeleteChat,
}) {
  const [backendOnline, setBackendOnline] = useState(null)

  useEffect(() => {
    let mounted = true
    async function checkHealth() {
      try {
        const res = await fetch(HEALTH_URL, { method: 'GET', signal: AbortSignal.timeout(3000) })
        if (mounted) setBackendOnline(res.ok)
      } catch {
        if (mounted) setBackendOnline(false)
      }
    }

    checkHealth()
    const interval = setInterval(checkHealth, 15000)
    return () => {
      mounted = false
      clearInterval(interval)
    }
  }, [])

  return (
    <aside className="sidebar">
      <div className="sidebar-brand">
        <div className="brand-logo">
          <Layers size={18} />
        </div>
        <span className="brand-title">MSME Studio</span>
      </div>

      <nav className="nav-group">
        <button
          className={`nav-item ${activePage === 'chat' ? 'active' : ''}`}
          onClick={() => onNavigate('chat')}
        >
          <MessageSquare size={16} />
          <span>Chat</span>
        </button>

        <button
          className={`nav-item ${activePage === 'upload' ? 'active' : ''}`}
          onClick={() => onNavigate('upload')}
        >
          <Upload size={16} />
          <span>Upload</span>
        </button>
      </nav>

      <div className="sidebar-divider" />

      <div className="chat-section">
        <div className="chat-section-header">
          <span className="section-label">History</span>
          <button
            className="new-chat-btn"
            onClick={() => {
              onNewChat()
              onNavigate('chat')
            }}
            title="New Chat"
          >
            <Plus size={14} />
            <span>New</span>
          </button>
        </div>

        <div className="chat-list">
          {chats.map((chat) => (
            <div
              key={chat.id}
              className={`chat-item ${chat.id === activeId && activePage === 'chat' ? 'active' : ''}`}
              onClick={() => {
                onSelect(chat.id)
                onNavigate('chat')
              }}
            >
              <span className="chat-title" title={chat.title}>
                {chat.title}
              </span>
              {chats.length > 1 && (
                <button
                  className="chat-delete-btn"
                  onClick={(e) => {
                    e.stopPropagation()
                    onDeleteChat(chat.id)
                  }}
                  title="Delete"
                >
                  <Trash2 size={13} />
                </button>
              )}
            </div>
          ))}
        </div>
      </div>

      <div className="sidebar-footer">
        <div className="status-indicator">
          <span
            className={`status-dot ${
              backendOnline === true ? 'online' : backendOnline === false ? 'offline' : 'checking'
            }`}
          />
          <span className="status-text">
            {backendOnline === true
              ? 'Connected'
              : backendOnline === false
              ? 'Disconnected'
              : 'Connecting...'}
          </span>
        </div>
      </div>
    </aside>
  )
}
