import { useState, useEffect, useRef } from 'react'
import { useParams } from 'react-router-dom'

type Message = {
  role: 'user' | 'assistant'
  content: string
}

type StylistInfo = {
  stylist_name: string
  bot_name: string
  location_city: string
  services: { name: string; duration_minutes: number; price_cents?: number }[]
}

export default function BookingPage() {
  const { slug } = useParams<{ slug: string }>()
  const [stylist, setStylist] = useState<StylistInfo | null>(null)
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [conversationId, setConversationId] = useState<string | null>(null)
  const [state, setState] = useState('INIT')
  const [loading, setLoading] = useState(false)
  const [initError, setInitError] = useState('')
  const bottomRef = useRef<HTMLDivElement>(null)
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null)

  // Load stylist info
  useEffect(() => {
    fetch(`/book/${slug}`, {
      headers: { 'Accept': 'application/json' }
    })
      .then((r) => {
        if (!r.ok) throw new Error('Booking page not found')
        return r.json()
      })
      .then((data) => {
        setStylist(data)
        // Kick off conversation immediately
        startConversation()
      })
      .catch((e) => setInitError(e.message))
  }, [slug])

  // Scroll to bottom on new messages
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  // Poll for message history (handles cases where state changes server-side)
  useEffect(() => {
    if (!conversationId || state === 'BOOKED' || state === 'ENDED' || state === 'CANCELLED') return

    pollRef.current = setInterval(async () => {
      try {
        const r = await fetch(
          `/book/${slug}/messages?conversation_id=${conversationId}`
        )
        if (!r.ok) return
        const data = await r.json()
        setMessages(data.history as Message[])
        setState(data.state)
      } catch (err) {
        // silent — polling is best effort
        console.debug('Polling error (non-critical):', err)
      }
    }, 3000)

    return () => {
      if (pollRef.current) clearInterval(pollRef.current)
    }
  }, [conversationId, state, slug])

  const startConversation = async () => {
    setLoading(true)
    try {
      const r = await fetch(`/book/${slug}/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: '__init__' }),
      })
      
      if (!r.ok) {
        const errorData = await r.json().catch(() => ({ detail: 'Connection failed' }))
        throw new Error(errorData.detail || 'Request failed')
      }
      
      const data = await r.json()
      setConversationId(data.conversation_id)
      setState(data.state)
      setMessages([{ role: 'assistant', content: data.reply }])
    } catch (err) {
      console.error('Start conversation error:', err)
      const errorMessage = err instanceof Error ? err.message : 'Could not connect. Please try refreshing.'
      setInitError(errorMessage)
    } finally {
      setLoading(false)
    }
  }

  const sendMessage = async () => {
    const text = input.trim()
    if (!text || loading || !conversationId) return

    setInput('')
    setMessages((prev) => [...prev, { role: 'user', content: text }])
    setLoading(true)

    try {
      const r = await fetch(`/book/${slug}/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ conversation_id: conversationId, message: text }),
      })
      
      if (!r.ok) {
        const errorData = await r.json().catch(() => ({ detail: 'Network error' }))
        throw new Error(errorData.detail || 'Request failed')
      }
      
      const data = await r.json()
      setState(data.state)
      setMessages((prev) => [...prev, { role: 'assistant', content: data.reply }])
    } catch (err) {
      console.error('Chat error:', err)
      const errorMessage = err instanceof Error ? err.message : 'Something went wrong. Please try again.'
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', content: errorMessage },
      ])
    } finally {
      setLoading(false)
    }
  }

  const handleKey = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      sendMessage()
    }
  }

  if (initError) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50">
        <p className="text-gray-500">{initError}</p>
      </div>
    )
  }

  const isDone = state === 'BOOKED' || state === 'ENDED' || state === 'CANCELLED'

  return (
    <div className="min-h-screen bg-gray-50 flex flex-col items-center py-6 px-4">
      {/* Header */}
      <div className="w-full max-w-lg mb-4">
        <div className="bg-white rounded-2xl shadow-sm px-5 py-4 flex items-center gap-3">
          <div className="w-10 h-10 rounded-full bg-indigo-100 flex items-center justify-center text-indigo-600 font-bold text-lg select-none">
            {stylist?.bot_name?.[0] ?? '✦'}
          </div>
          <div>
            <p className="font-semibold text-gray-900 leading-none">
              {stylist?.bot_name ?? '…'}
            </p>
            <p className="text-xs text-gray-400 mt-0.5">
              Booking assistant for {stylist?.stylist_name ?? '…'}
            </p>
          </div>
        </div>
      </div>

      {/* Chat window */}
      <div className="w-full max-w-lg flex-1 bg-white rounded-2xl shadow-sm flex flex-col overflow-hidden">
        <div className="flex-1 overflow-y-auto px-4 py-5 space-y-3" style={{ maxHeight: '60vh' }}>
          {messages.map((msg, i) => (
            <div
              key={i}
              className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
            >
              <div
                className={`max-w-xs lg:max-w-sm px-4 py-2.5 rounded-2xl text-sm whitespace-pre-wrap leading-relaxed ${
                  msg.role === 'user'
                    ? 'bg-indigo-600 text-white rounded-br-sm'
                    : 'bg-gray-100 text-gray-900 rounded-bl-sm'
                }`}
                dangerouslySetInnerHTML={{ __html: linkify(msg.content) }}
              />
            </div>
          ))}
          {loading && (
            <div className="flex justify-start">
              <div className="bg-gray-100 text-gray-400 px-4 py-2.5 rounded-2xl rounded-bl-sm text-sm">
                …
              </div>
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        {/* Input */}
        <div className="border-t border-gray-100 px-4 py-3 flex gap-2">
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKey}
            disabled={loading || isDone}
            placeholder={isDone ? 'Booking complete' : 'Type a message…'}
            className="flex-1 px-4 py-2 rounded-full border border-gray-200 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-300 disabled:opacity-50"
          />
          <button
            onClick={sendMessage}
            disabled={loading || isDone || !input.trim()}
            className="px-4 py-2 bg-indigo-600 text-white rounded-full text-sm font-medium hover:bg-indigo-700 disabled:opacity-40 transition-colors"
          >
            Send
          </button>
        </div>
      </div>

      <p className="mt-4 text-xs text-gray-400">Powered by OneChair</p>
    </div>
  )
}

/** Turn raw URLs in text into clickable anchor tags */
function linkify(text: string): string {
  return text.replace(
    /(https?:\/\/[^\s]+)/g,
    '<a href="$1" target="_blank" rel="noopener" class="underline break-all">$1</a>'
  )
}
