import { useEffect, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { apiGet, apiPost, apiPut } from '../../hooks/useApi'

type GoogleCalendar = {
  id: string
  summary: string
  primary?: boolean
}

export default function GoogleCallback() {
  const [searchParams] = useSearchParams()
  const navigate = useNavigate()
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [calendars, setCalendars] = useState<GoogleCalendar[]>([])
  const [selectedCalendar, setSelectedCalendar] = useState<string | null>(null)
  const [selecting, setSelecting] = useState(false)
  const [step, setStep] = useState<'oauth' | 'select'>('oauth')

  useEffect(() => {
    const code = searchParams.get('code')
    if (!code) {
      setError('Missing authorization code')
      setLoading(false)
      return
    }

    apiPost('/api/auth/google/callback', { code })
      .then(() => {
        setStep('select')
        loadCalendars()
      })
      .catch((err: Error) => {
        setError(err.message)
        setLoading(false)
      })
  }, [searchParams])

  const loadCalendars = async () => {
    try {
      const data = await apiGet<{ calendars: GoogleCalendar[] }>('/api/auth/google/calendars')
      setCalendars(data.calendars)
      
      // Auto-select primary calendar if available
      const primary = data.calendars.find(c => c.primary)
      if (primary) {
        setSelectedCalendar(primary.id)
      }
      
      setLoading(false)
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to load calendars')
      setLoading(false)
    }
  }

  const handleSelectCalendar = async () => {
    if (!selectedCalendar) return
    
    setSelecting(true)
    try {
      await apiPut('/api/auth/google/calendar', { calendar_id: selectedCalendar })
      navigate('/dashboard?connected=google')
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to select calendar')
      setSelecting(false)
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-gray-50">
      <div className="text-center max-w-md w-full px-4">
        {error ? (
          <>
            <p className="text-red-600 mb-4">{error}</p>
            <button onClick={() => navigate('/dashboard')} className="text-indigo-600">
              Back to dashboard
            </button>
          </>
        ) : loading ? (
          <p className="text-gray-600">Connecting Google Calendar...</p>
        ) : step === 'select' && (
          <div className="bg-white rounded-lg shadow p-6">
            <h2 className="text-xl font-semibold mb-2">Select your calendar</h2>
            <p className="text-sm text-gray-500 mb-4">
              Choose which Google Calendar to use for appointments
            </p>
            
            {calendars.length === 0 ? (
              <p className="text-gray-500">No calendars found</p>
            ) : (
              <div className="space-y-2 mb-4">
                {calendars.map((cal) => (
                  <button
                    key={cal.id}
                    onClick={() => setSelectedCalendar(cal.id)}
                    className={`w-full text-left px-4 py-3 rounded-lg border ${
                      selectedCalendar === cal.id
                        ? 'border-indigo-500 bg-indigo-50 ring-2 ring-indigo-200'
                        : 'border-gray-200 hover:border-gray-300'
                    }`}
                  >
                    <div className="font-medium">{cal.summary}</div>
                    {cal.primary && (
                      <div className="text-xs text-indigo-600">Primary calendar</div>
                    )}
                  </button>
                ))}
              </div>
            )}
            
            <button
              onClick={handleSelectCalendar}
              disabled={!selectedCalendar || selecting}
              className="w-full px-4 py-2 bg-indigo-600 text-white rounded-md text-sm hover:bg-indigo-700 disabled:opacity-50"
            >
              {selecting ? 'Connecting...' : 'Connect Calendar'}
            </button>
          </div>
        )}
      </div>
    </div>
  )
}
