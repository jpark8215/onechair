import { useState, useEffect } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { apiGet, apiPost } from '../../hooks/useApi'

type Message = {
  role: 'user' | 'assistant'
  content: string
}

type ConversationDetail = {
  id: string
  state: string
  client_name: string | null
  client_email: string | null
  client_phone: string | null
  collected: Record<string, any>
  history: Message[]
  last_message_at: string | null
  created_at: string | null
}

export default function ConversationDetails() {
  const { conversationId } = useParams<{ conversationId: string }>()
  const navigate = useNavigate()
  const [conversation, setConversation] = useState<ConversationDetail | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [triggering, setTriggering] = useState(false)
  const [triggerSuccess, setTriggerSuccess] = useState('')

  useEffect(() => {
    loadConversation()
  }, [conversationId])

  const loadConversation = async () => {
    setLoading(true)
    setError('')
    try {
      const data = await apiGet<ConversationDetail>(`/api/conversations/${conversationId}`)
      setConversation(data)
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to load conversation')
    } finally {
      setLoading(false)
    }
  }

  const handleManualWebhookTrigger = async () => {
    if (!conversationId) {
      setError('Conversation ID not available')
      return
    }
    setTriggering(true)
    setTriggerSuccess('')
    setError('')
    try {
      await apiPost(`/api/webhooks/stripe/manual-trigger?conversation_id=${conversationId}`, {})
      setTriggerSuccess('Appointment created successfully! Check your calendar and email.')
      // Reload conversation to see updated state
      await loadConversation()
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to trigger webhook')
    } finally {
      setTriggering(false)
    }
  }

  if (loading) return <div className="p-8">Loading…</div>
  if (error) return <div className="p-8 text-red-600">{error}</div>
  if (!conversation) return <div className="p-8">Conversation not found</div>

  const collected = conversation.collected || {}

  return (
    <div className="min-h-screen bg-gray-50">
      <nav className="bg-white shadow">
        <div className="max-w-4xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between">
          <button 
            onClick={() => navigate('/dashboard?tab=conversations')}
            className="text-sm font-medium text-gray-600 hover:text-gray-900"
          >
            ← Back to Conversations
          </button>
          <span className="text-xl font-bold">OneChair</span>
        </div>
      </nav>

      <div className="max-w-4xl mx-auto px-4 sm:px-6 py-8 space-y-6">
        {/* Header */}
        <div className="bg-white shadow rounded-lg p-6">
          <div className="flex justify-between items-start">
            <div>
              <h1 className="text-2xl font-bold text-gray-900">
                {collected.client_name || conversation.client_name || 'Unknown Client'}
              </h1>
              <div className="mt-2 text-sm text-gray-500">
                {conversation.client_email && <span>{conversation.client_email}</span>}
                {conversation.client_email && conversation.client_phone && <span> • </span>}
                {conversation.client_phone && <span>{conversation.client_phone}</span>}
              </div>
            </div>
            <span className={`px-3 py-1 rounded-full text-sm font-medium ${
              conversation.state === 'BOOKED' ? 'bg-green-100 text-green-800' :
              conversation.state === 'TENTATIVE' ? 'bg-yellow-100 text-yellow-800' :
              conversation.state === 'CONFLICT' ? 'bg-red-100 text-red-800' :
              conversation.state === 'ENDED' ? 'bg-gray-100 text-gray-800' :
              conversation.state === 'AWAITING_PAYMENT' ? 'bg-yellow-100 text-yellow-800' :
              'bg-blue-100 text-blue-800'
            }`}>
              {conversation.state.replace('_', ' ')}
            </span>
          </div>
          <div className="mt-4 text-xs text-gray-400">
            Created: {conversation.created_at ? new Date(conversation.created_at).toLocaleString() : 'N/A'}
            {' • '}
            Last activity: {conversation.last_message_at ? new Date(conversation.last_message_at).toLocaleString() : 'N/A'}
          </div>
        </div>

        {/* Collected Information */}
        <div className="bg-white shadow rounded-lg p-6">
          <h2 className="text-lg font-semibold mb-4">Booking Details</h2>
          <div className="grid gap-4 sm:grid-cols-2">
            {collected.service && (
              <div>
                <label className="block text-xs text-gray-500 mb-1">Service</label>
                <div className="text-sm font-medium">{collected.service}</div>
              </div>
            )}
            {collected.requested_datetime && (
              <div>
                <label className="block text-xs text-gray-500 mb-1">Requested Time</label>
                <div className="text-sm font-medium">{collected.requested_datetime}</div>
              </div>
            )}
            {collected.start_time && (
              <div>
                <label className="block text-xs text-gray-500 mb-1">Start Time</label>
                <div className="text-sm font-medium">{new Date(collected.start_time).toLocaleString()}</div>
              </div>
            )}
            {collected.end_time && (
              <div>
                <label className="block text-xs text-gray-500 mb-1">End Time</label>
                <div className="text-sm font-medium">{new Date(collected.end_time).toLocaleString()}</div>
              </div>
            )}
            {collected.service_duration_minutes && (
              <div>
                <label className="block text-xs text-gray-500 mb-1">Duration</label>
                <div className="text-sm font-medium">{collected.service_duration_minutes} minutes</div>
              </div>
            )}
            {collected.service_price_cents && (
              <div>
                <label className="block text-xs text-gray-500 mb-1">Price</label>
                <div className="text-sm font-medium">${(collected.service_price_cents / 100).toFixed(2)}</div>
              </div>
            )}
          </div>
        </div>

        {/* Conversation History */}
        <div className="bg-white shadow rounded-lg p-6">
          <h2 className="text-lg font-semibold mb-4">Conversation History</h2>
          <div className="space-y-3 max-h-96 overflow-y-auto">
            {conversation.history.length === 0 ? (
              <p className="text-gray-500 text-sm">No messages yet.</p>
            ) : (
              conversation.history.map((msg, i) => (
                <div
                  key={i}
                  className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
                >
                  <div
                    className={`max-w-md px-4 py-2 rounded-2xl text-sm whitespace-pre-wrap leading-relaxed ${
                      msg.role === 'user'
                        ? 'bg-indigo-600 text-white rounded-br-sm'
                        : 'bg-gray-100 text-gray-900 rounded-bl-sm'
                    }`}
                  >
                    {msg.content}
                  </div>
                </div>
              ))
            )}
          </div>
        </div>

        {/* Actions */}
        {conversation.state === 'AWAITING_PAYMENT' && (
          <div className="bg-yellow-50 border border-yellow-200 rounded-lg p-4">
            <p className="text-sm text-yellow-800 mb-3">
              This conversation is awaiting payment completion. Since webhooks aren't configured for local development, you can manually trigger the appointment creation.
            </p>
            <button
              onClick={handleManualWebhookTrigger}
              disabled={triggering}
              className="px-4 py-2 bg-indigo-600 text-white rounded-md text-sm hover:bg-indigo-700 disabled:opacity-50"
            >
              {triggering ? 'Creating Appointment...' : 'Create Appointment Manually'}
            </button>
            {triggerSuccess && (
              <div className="mt-3 text-sm text-green-700 bg-green-50 p-2 rounded">
                {triggerSuccess}
              </div>
            )}
            {error && (
              <div className="mt-3 text-sm text-red-700 bg-red-50 p-2 rounded">
                {error}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  )
}