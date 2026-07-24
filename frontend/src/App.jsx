import { useEffect, useMemo, useRef, useState } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import {
  Plus,
  Trash2,
  Pencil,
  Send,
  Settings2,
  Sun,
  Moon,
  Stethoscope,
  Sparkles,
  Check,
  X,
} from 'lucide-react'
import './App.css'

const BACKEND_URL = import.meta.env.VITE_BACKEND_URL || 'http://127.0.0.1:8000'
const STORAGE_KEY = 'healthchat.state.v1'
const MODELS = ['llama-3.3-70b-versatile', 'llama-3.1-8b-instant', 'openai/gpt-oss-120b', 'openai/gpt-oss-20b']

const SUGGESTIONS = [
  'What are common symptoms of dehydration?',
  'How much sleep do adults need each night?',
  'What foods help lower cholesterol?',
  'When should I see a doctor for a headache?',
]

function uid() {
  return Math.random().toString(36).slice(2) + Date.now().toString(36)
}

function newChat(n) {
  return {
    id: uid(),
    name: `Chat ${n}`,
    messages: [],
  }
}

function loadState() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (!raw) return null
    return JSON.parse(raw)
  } catch {
    return null
  }
}

export default function App() {
  const initial = useMemo(() => loadState(), [])

  const [chats, setChats] = useState(() => initial?.chats ?? [newChat(1)])
  const [activeId, setActiveId] = useState(() => initial?.activeId ?? initial?.chats?.[0]?.id ?? chats[0].id)
  const [model, setModel] = useState(() =>
    initial?.model && MODELS.includes(initial.model) ? initial.model : MODELS[0]
  )
  const [temperature, setTemperature] = useState(() => initial?.temperature ?? 0.2)
  const [useRefine, setUseRefine] = useState(() => initial?.useRefine ?? true)
  const [showRefined, setShowRefined] = useState(() => initial?.showRefined ?? true)
  const [theme, setTheme] = useState(() => initial?.theme ?? 'system')

  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [settingsOpen, setSettingsOpen] = useState(false)
  const [editingId, setEditingId] = useState(null)
  const [editingName, setEditingName] = useState('')
  const [backendOnline, setBackendOnline] = useState(null)

  const scrollRef = useRef(null)
  const textareaRef = useRef(null)

  const activeChat = chats.find((c) => c.id === activeId) ?? chats[0]

  useEffect(() => {
    localStorage.setItem(
      STORAGE_KEY,
      JSON.stringify({ chats, activeId, model, temperature, useRefine, showRefined, theme })
    )
  }, [chats, activeId, model, temperature, useRefine, showRefined, theme])

  useEffect(() => {
    if (theme === 'system') {
      document.documentElement.removeAttribute('data-theme')
    } else {
      document.documentElement.setAttribute('data-theme', theme)
    }
  }, [theme])

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight
    }
  }, [activeChat?.messages, loading, activeId])

  useEffect(() => {
    let cancelled = false
    fetch(`${BACKEND_URL}/health`)
      .then((r) => (r.ok ? r.json() : Promise.reject()))
      .then(() => !cancelled && setBackendOnline(true))
      .catch(() => !cancelled && setBackendOnline(false))
    return () => {
      cancelled = true
    }
  }, [])

  function updateActiveMessages(updater) {
    setChats((prev) =>
      prev.map((c) => (c.id === activeId ? { ...c, messages: updater(c.messages) } : c))
    )
  }

  function handleNewChat() {
    const n = chats.length + 1
    const chat = newChat(n)
    setChats((prev) => [chat, ...prev])
    setActiveId(chat.id)
    setInput('')
  }

  function handleDeleteChat(id) {
    if (chats.length <= 1) return
    setChats((prev) => prev.filter((c) => c.id !== id))
    if (id === activeId) {
      const remaining = chats.filter((c) => c.id !== id)
      setActiveId(remaining[0].id)
    }
  }

  function startRename(chat) {
    setEditingId(chat.id)
    setEditingName(chat.name)
  }

  function commitRename() {
    if (editingName.trim()) {
      setChats((prev) =>
        prev.map((c) => (c.id === editingId ? { ...c, name: editingName.trim() } : c))
      )
    }
    setEditingId(null)
  }

  function autoResize() {
    const el = textareaRef.current
    if (!el) return
    el.style.height = 'auto'
    el.style.height = Math.min(el.scrollHeight, 200) + 'px'
  }

  async function sendMessage(text) {
    const trimmed = text.trim()
    if (!trimmed || loading) return

    const history = [...activeChat.messages, { role: 'user', content: trimmed }]
    updateActiveMessages(() => history)
    setInput('')
    setError(null)
    setLoading(true)
    requestAnimationFrame(autoResize)

    if (activeChat.messages.length === 0) {
      const autoName = trimmed.length > 32 ? trimmed.slice(0, 32) + '…' : trimmed
      setChats((prev) => prev.map((c) => (c.id === activeId ? { ...c, name: autoName } : c)))
    }

    try {
      const res = await fetch(`${BACKEND_URL}/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          history,
          user_input: trimmed,
          model,
          temperature,
          use_refine: useRefine,
        }),
      })
      if (!res.ok) throw new Error(`Server responded ${res.status}`)
      const data = await res.json()

      const assistantMsg = {
        role: 'assistant',
        content: data.answer ?? 'No answer',
        refined: data.refined_query ?? null,
        refinerError: data.refiner_error ?? null,
      }
      updateActiveMessages((msgs) => [...msgs, assistantMsg])
    } catch (e) {
      setError(e.message || 'Failed to reach backend')
      updateActiveMessages((msgs) => [
        ...msgs,
        { role: 'assistant', content: `⚠️ Backend error: ${e.message}`, isError: true },
      ])
    } finally {
      setLoading(false)
    }
  }

  function handleSubmit(e) {
    e.preventDefault()
    sendMessage(input)
  }

  function handleKeyDown(e) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      sendMessage(input)
    }
  }

  function cycleTheme() {
    setTheme((t) => (t === 'system' ? 'light' : t === 'light' ? 'dark' : 'system'))
  }

  return (
    <div className="app">
      <aside className="sidebar">
        <div className="sidebar-header">
          <div className="brand">
            <Stethoscope size={20} strokeWidth={2.2} />
            <span>Healthcare AI</span>
          </div>
          <button className="icon-btn" title="Toggle theme" onClick={cycleTheme}>
            {theme === 'dark' ? <Moon size={16} /> : theme === 'light' ? <Sun size={16} /> : <Sparkles size={16} />}
          </button>
        </div>

        <button className="new-chat-btn" onClick={handleNewChat}>
          <Plus size={16} />
          New chat
        </button>

        <div className="chat-list">
          {chats.map((chat) => (
            <div key={chat.id} className={`chat-item ${chat.id === activeId ? 'active' : ''}`}>
              {editingId === chat.id ? (
                <div className="chat-rename">
                  <input
                    autoFocus
                    value={editingName}
                    onChange={(e) => setEditingName(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter') commitRename()
                      if (e.key === 'Escape') setEditingId(null)
                    }}
                  />
                  <button className="icon-btn" onClick={commitRename}>
                    <Check size={14} />
                  </button>
                  <button className="icon-btn" onClick={() => setEditingId(null)}>
                    <X size={14} />
                  </button>
                </div>
              ) : (
                <>
                  <button className="chat-item-name" onClick={() => setActiveId(chat.id)}>
                    {chat.name}
                  </button>
                  <div className="chat-item-actions">
                    <button className="icon-btn" title="Rename" onClick={() => startRename(chat)}>
                      <Pencil size={13} />
                    </button>
                    <button
                      className="icon-btn danger"
                      title="Delete"
                      onClick={() => handleDeleteChat(chat.id)}
                      disabled={chats.length <= 1}
                    >
                      <Trash2 size={13} />
                    </button>
                  </div>
                </>
              )}
            </div>
          ))}
        </div>

        <div className="sidebar-footer">
          <button className="settings-toggle" onClick={() => setSettingsOpen((s) => !s)}>
            <Settings2 size={15} />
            Settings
          </button>
          {settingsOpen && (
            <div className="settings-panel">
              <label>
                Model
                <select value={model} onChange={(e) => setModel(e.target.value)}>
                  {MODELS.map((m) => (
                    <option key={m} value={m}>
                      {m}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Temperature: {temperature.toFixed(2)}
                <input
                  type="range"
                  min="0"
                  max="1"
                  step="0.05"
                  value={temperature}
                  onChange={(e) => setTemperature(parseFloat(e.target.value))}
                />
              </label>
              <label className="checkbox-row">
                <input type="checkbox" checked={useRefine} onChange={(e) => setUseRefine(e.target.checked)} />
                Refine queries (beta)
              </label>
              <label className="checkbox-row">
                <input
                  type="checkbox"
                  checked={showRefined}
                  onChange={(e) => setShowRefined(e.target.checked)}
                />
                Show refined query
              </label>
              <div className="backend-status">
                <span className={`status-dot ${backendOnline ? 'online' : backendOnline === false ? 'offline' : ''}`} />
                {backendOnline === null ? 'Checking backend…' : backendOnline ? 'Backend online' : 'Backend offline'}
              </div>
            </div>
          )}
        </div>
      </aside>

      <main className="main">
        <header className="main-header">
          <h1>{activeChat.name}</h1>
          <span className="banner">Health-related questions only</span>
        </header>

        <div className="messages" ref={scrollRef}>
          {activeChat.messages.length === 0 ? (
            <div className="empty-state">
              <div className="empty-icon">
                <Stethoscope size={32} />
              </div>
              <h2>How can I help with your health question?</h2>
              <div className="suggestions">
                {SUGGESTIONS.map((s) => (
                  <button key={s} className="suggestion-chip" onClick={() => sendMessage(s)}>
                    {s}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            activeChat.messages.map((m, i) => (
              <div key={i} className={`message-row ${m.role}`}>
                <div className={`avatar ${m.role}`}>
                  {m.role === 'user' ? 'U' : <Stethoscope size={15} />}
                </div>
                <div className="bubble-col">
                  {m.role === 'assistant' && m.refined && showRefined && (
                    <div className="refined-note">Refined query: “{m.refined}”</div>
                  )}
                  <div className={`bubble ${m.role} ${m.isError ? 'error' : ''}`}>
                    {m.role === 'assistant' ? (
                      <ReactMarkdown remarkPlugins={[remarkGfm]}>{m.content}</ReactMarkdown>
                    ) : (
                      m.content
                    )}
                  </div>
                </div>
              </div>
            ))
          )}

          {loading && (
            <div className="message-row assistant">
              <div className="avatar assistant">
                <Stethoscope size={15} />
              </div>
              <div className="bubble-col">
                <div className="bubble assistant typing">
                  <span className="dot" />
                  <span className="dot" />
                  <span className="dot" />
                </div>
              </div>
            </div>
          )}
        </div>

        <form className="composer" onSubmit={handleSubmit}>
          <textarea
            ref={textareaRef}
            value={input}
            onChange={(e) => {
              setInput(e.target.value)
              autoResize()
            }}
            onKeyDown={handleKeyDown}
            placeholder="Ask a health-related question…"
            rows={1}
          />
          <button type="submit" className="send-btn" disabled={!input.trim() || loading}>
            <Send size={17} />
          </button>
        </form>
      </main>
    </div>
  )
}
