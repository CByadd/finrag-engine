import { useState } from 'react'
import Sidebar from './components/Sidebar'
import ChatWindow from './components/ChatWindow'
import InputBar from './components/InputBar'
import UploadPage from './components/UploadPage'
import './App.css'

const API_URL = 'http://localhost:8000/ask'

function newEmptyChat() {
  return { id: Date.now(), title: 'New chat', messages: [] }
}

export default function App() {
  const [activePage, setActivePage] = useState('chat')
  const [chats, setChats] = useState([newEmptyChat()])
  const [activeId, setActiveId] = useState(chats[0].id)
  const [loading, setLoading] = useState(false)

  const activeChat = chats.find((c) => c.id === activeId) || chats[0]

  function updateActiveMessages(updater) {
    setChats((prev) =>
      prev.map((c) => (c.id === activeId ? { ...c, messages: updater(c.messages) } : c))
    )
  }

  function startNewChat() {
    const chat = newEmptyChat()
    setChats((prev) => [chat, ...prev])
    setActiveId(chat.id)
    setActivePage('chat')
  }

  function deleteChat(idToDelete) {
    setChats((prev) => {
      const remaining = prev.filter((c) => c.id !== idToDelete)
      if (remaining.length === 0) {
        const fresh = newEmptyChat()
        setActiveId(fresh.id)
        return [fresh]
      }
      if (activeId === idToDelete) {
        setActiveId(remaining[0].id)
      }
      return remaining
    })
  }

  async function sendMessage(question) {
    if (!question.trim() || loading) return

    setActivePage('chat')

    updateActiveMessages((msgs) => [
      ...msgs,
      { role: 'user', text: question },
      { role: 'assistant', text: '' },
    ])

    setChats((prev) =>
      prev.map((c) =>
        c.id === activeId && c.title === 'New chat' ? { ...c, title: question.slice(0, 36) } : c
      )
    )
    setLoading(true)

    try {
      const res = await fetch(API_URL, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question }),
      })

      if (!res.ok) {
        throw new Error(`Server returned status ${res.status}`)
      }

      const reader = res.body.getReader()
      const decoder = new TextDecoder()

      while (true) {
        const { value, done } = await reader.read()
        if (done) break
        const chunkText = decoder.decode(value, { stream: true })
        updateActiveMessages((msgs) => {
          const updated = [...msgs]
          const last = updated[updated.length - 1]
          updated[updated.length - 1] = { ...last, text: last.text + chunkText }
          return updated
        })
      }
    } catch (err) {
      updateActiveMessages((msgs) => [
        ...msgs.slice(0, -1),
        {
          role: 'assistant',
          text: 'Error: Could not reach the MSME backend engine. Please check that the backend server is running at http://localhost:8000.',
        },
      ])
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="app-layout">
      <Sidebar
        activePage={activePage}
        onNavigate={setActivePage}
        chats={chats}
        activeId={activeId}
        onSelect={setActiveId}
        onNewChat={startNewChat}
        onDeleteChat={deleteChat}
      />

      <main className="main-content">
        {activePage === 'upload' ? (
          <UploadPage
            onGoToChat={() => {
              setActivePage('chat')
            }}
          />
        ) : (
          <div className="chat-view-container">
            <ChatWindow
              messages={activeChat.messages}
              onSelectPrompt={sendMessage}
              activeChatTitle={activeChat.title}
            />
            <InputBar onSend={sendMessage} disabled={loading} />
          </div>
        )}
      </main>
    </div>
  )
}
