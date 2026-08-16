import { useState, useEffect } from 'react'
import { supabase } from '../../supabase'
import { useNavigate } from 'react-router-dom'
import { apiGet, apiPatch, apiPost } from '../../hooks/useApi'
import type { Appointment, SetupStatus, ServiceItem, StylistProfile, Tab, Conversation } from '../../types'
import SetupCard from '../../components/SetupCard'
import BookingLinkCard from '../../components/BookingLinkCard'
import SettingsForm from '../../components/SettingsForm'
import StripeOnboarding from '../../components/StripeOnboarding'

export default function Dashboard() {
  const [tab, setTab] = useState<Tab>('setup')
  const [appointments, setAppointments] = useState<Appointment[]>([])
  const [conversations, setConversations] = useState<Conversation[]>([])
  const [setupStatus, setSetupStatus] = useState<SetupStatus | null>(null)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [showStripeOnboarding, setShowStripeOnboarding] = useState(false)
  const navigate = useNavigate()

  // Settings form state
  const [locationCity, setLocationCity] = useState('')
  const [businessZip, setBusinessZip] = useState('')
  const [serviceRadius, setServiceRadius] = useState(30)
  const [depositDollars, setDepositDollars] = useState(20)
  const [botName, setBotName] = useState('')
  const [services, setServices] = useState<ServiceItem[]>([])

  useEffect(() => { loadDashboard() }, [])

  // Refresh when window gains focus
  useEffect(() => {
    const handleFocus = () => {
      loadDashboard()
    }

    window.addEventListener('focus', handleFocus)
    return () => window.removeEventListener('focus', handleFocus)
  }, [])

  useEffect(() => {
    const params = new URLSearchParams(window.location.search)
    if (params.get('connected') === 'stripe' || params.get('connected') === 'google') {
      loadDashboard()
      window.history.replaceState({}, '', window.location.pathname)
    }
    if (params.get('stripe_onboarding') === 'complete') {
      loadDashboard()
      window.history.replaceState({}, '', window.location.pathname)
    }
  }, [])

  const loadDashboard = async () => {
    setLoading(true)
    setError('')
    try {
      const { data: { session } } = await supabase.auth.getSession()
      if (!session) { navigate('/login'); return }

      try {
        const status = await apiGet<SetupStatus>('/api/stylists/me/setup-status')
        setSetupStatus(status)
        populateForm(status.profile)
        
        // Auto-verify Stripe status if they have an account ID but aren't marked as onboarded
        if (status.profile.stripe_account_id && !status.checks.stripe_connected) {
          try {
            await apiPost('/api/auth/stripe/verify-onboarding', {})
            // Reload status after verification
            const updatedStatus = await apiGet<SetupStatus>('/api/stylists/me/setup-status')
            setSetupStatus(updatedStatus)
            populateForm(updatedStatus.profile)
          } catch (verifyError) {
            console.log('Stripe verification failed, user may need to complete onboarding')
          }
        }
        
        // Removed auto-navigation to appointments tab to preserve user's tab selection
        // if (status.checks.ready_for_bookings) setTab('appointments')
      } catch {
        navigate('/onboarding')
        return
      }

      const apptData = await apiGet<{ appointments: Appointment[] }>('/api/appointments')
      setAppointments(apptData.appointments || [])

      const convData = await apiGet<{ conversations: Conversation[] }>('/api/conversations')
      setConversations(convData.conversations || [])
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to load dashboard')
    } finally {
      setLoading(false)
    }
  }

  const populateForm = (profile: StylistProfile) => {
    setLocationCity(profile.location_city || '')
    setBusinessZip(profile.business_zip || '')
    setServiceRadius(profile.service_radius_miles || 30)
    setDepositDollars((profile.default_deposit_amount || 0) / 100)
    setBotName(profile.bot_name || '')
    setServices(profile.services || [])
  }

  const handleLogout = async () => {
    await supabase.auth.signOut()
    navigate('/login')
  }

  const handleConnectStripe = async () => {
    setShowStripeOnboarding(true)
  }

  const handleConnectGoogle = async () => {
    const data = await apiGet<{ oauth_url: string }>('/api/auth/google/oauth-url')
    window.location.href = data.oauth_url
  }

  const handleSaveSettings = async () => {
    setSaving(true); setError(''); setSuccess('')
    try {
      await apiPatch('/api/stylists/me', {
        location_city: locationCity,
        business_zip: businessZip,
        service_radius_miles: serviceRadius,
        default_deposit_amount: Math.round(depositDollars * 100),
        bot_name: botName || null,
      })
      setSuccess('Settings saved')
      await loadDashboard()
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to save')
    } finally {
      setSaving(false)
    }
  }

  const handleSaveServices = async () => {
    setSaving(true); setError(''); setSuccess('')
    try {
      await apiPatch('/api/stylists/me', { services })
      setSuccess('Services saved')
      await loadDashboard()
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to save services')
    } finally {
      setSaving(false)
    }
  }

  if (loading) return <div className="p-8">Loading…</div>

  const profile = setupStatus?.profile
  const checks = setupStatus?.checks
  const bookingUrl = profile?.slug
    ? `${window.location.origin}/book/${profile.slug}`
    : null

  return (
    <div className="min-h-screen bg-gray-50">
      <nav className="bg-white shadow">
        <div className="max-w-4xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between">
          <div className="flex items-center gap-8">
            <span className="text-xl font-bold">OneChair</span>
            <div className="flex gap-4">
              <button onClick={() => setTab('setup')}
                className={`text-sm font-medium ${tab === 'setup' ? 'text-indigo-600' : 'text-gray-500'}`}>
                Setup
              </button>
              <button onClick={() => setTab('appointments')}
                className={`text-sm font-medium ${tab === 'appointments' ? 'text-indigo-600' : 'text-gray-500'}`}>
                Appointments
              </button>
              <button onClick={() => setTab('conversations')}
                className={`text-sm font-medium ${tab === 'conversations' ? 'text-indigo-600' : 'text-gray-500'}`}>
                Conversations
              </button>
            </div>
          </div>
          <button onClick={handleLogout} className="px-4 py-2 bg-gray-100 text-gray-700 rounded-md text-sm hover:bg-gray-200">
            Logout
          </button>
        </div>
      </nav>

      <div className="max-w-4xl mx-auto px-4 sm:px-6 py-8 space-y-6">
        {error && <div className="bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded">{error}</div>}
        {success && <div className="bg-green-50 border border-green-200 text-green-700 px-4 py-3 rounded">{success}</div>}

        {tab === 'setup' && checks && profile && (
          <>
            <BookingLinkCard bookingUrl={bookingUrl} />

            {showStripeOnboarding && !checks.stripe_connected && (
              <StripeOnboarding 
                onComplete={() => {
                  setShowStripeOnboarding(false)
                  loadDashboard()
                }}
                onRefresh={() => loadDashboard()}
              />
            )}

            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              <SetupCard title="Profile" done={checks.profile_complete} />
              <SetupCard title="Location" done={checks.location_geocoded} />
              <SetupCard title="Services" done={checks.services_configured} />
              <SetupCard 
                title="Stripe payments" 
                done={checks.stripe_connected} 
                onConnect={handleConnectStripe}
              />
              <SetupCard 
                title="Google Calendar" 
                done={checks.google_calendar_connected} 
                optional 
                onConnect={handleConnectGoogle}
              />
            </div>

            {!checks.ready_for_bookings && (
              <div className="bg-yellow-50 border border-yellow-200 text-yellow-800 px-4 py-3 rounded">
                Complete the setup checklist above to start accepting bookings.
              </div>
            )}

            <SettingsForm
              locationCity={locationCity}
              setLocationCity={setLocationCity}
              businessZip={businessZip}
              setBusinessZip={setBusinessZip}
              serviceRadius={serviceRadius}
              setServiceRadius={setServiceRadius}
              depositDollars={depositDollars}
              setDepositDollars={setDepositDollars}
              botName={botName}
              setBotName={setBotName}
              services={services}
              setServices={setServices}
              saving={saving}
              onSaveSettings={handleSaveSettings}
              onSaveServices={handleSaveServices}
            />
          </>
        )}

        {tab === 'appointments' && (
          <div className="bg-white shadow rounded-lg p-6">
            <h2 className="text-lg font-semibold mb-4">Appointments</h2>
            {appointments.length === 0 ? (
              <p className="text-gray-500">No appointments yet.</p>
            ) : (
              <div className="space-y-3">
                {appointments.map((appt) => {
                  return (
                    <div key={appt.id} className="border border-gray-200 rounded p-4">
                      <div className="font-medium">{appt.client_name}</div>
                      <div className="text-sm text-gray-500">{new Date(appt.start_time).toLocaleString()}</div>
                      <div className="text-sm text-gray-500">{appt.service_name || appt.service_description || 'Service'}</div>
                      <div className="mt-2">
                        <span className={`px-2 py-1 rounded text-xs ${
                          appt.status === 'confirmed' ? 'bg-green-100 text-green-800' :
                          appt.status === 'conflict' ? 'bg-red-100 text-red-800' :
                          appt.status === 'cancelled' ? 'bg-red-100 text-red-800' :
                          appt.status === 'tentative' ? 'bg-yellow-100 text-yellow-800' :
                          'bg-gray-100 text-gray-800'
                        }`}>
                          {appt.status}
                        </span>
                        {appt.conflict_reason && (
                          <div className="mt-1 text-xs text-red-600">
                            ⚠️ {appt.conflict_reason}
                          </div>
                        )}
                      </div>
                    </div>
                  )
                })}
              </div>
            )}
          </div>
        )}

        {tab === 'conversations' && (
          <div className="bg-white shadow rounded-lg p-6">
            <h2 className="text-lg font-semibold mb-4">Conversations</h2>
            {conversations.length === 0 ? (
              <p className="text-gray-500">No conversations yet.</p>
            ) : (
              <div className="space-y-3">
                {conversations.map((conv) => (
                  <div key={conv.id} className="border border-gray-200 rounded p-4 hover:bg-gray-50 transition-colors">
                    <div className="flex justify-between items-start">
                      <div className="flex-1">
                        <div className="font-medium text-gray-900">
                          {conv.client_name || 'Unknown Client'}
                        </div>
                        <div className="text-sm text-gray-500 mt-1">
                          {conv.client_email && <span>{conv.client_email}</span>}
                          {conv.client_email && conv.client_phone && <span> • </span>}
                          {conv.client_phone && <span>{conv.client_phone}</span>}
                        </div>
                      </div>
                      <div className="flex flex-col items-end gap-2">
                        <span className={`px-2 py-1 rounded text-xs font-medium ${
                          conv.state === 'BOOKED' ? 'bg-green-100 text-green-800' :
                          conv.state === 'TENTATIVE' ? 'bg-yellow-100 text-yellow-800' :
                          conv.state === 'CONFLICT' ? 'bg-red-100 text-red-800' :
                          conv.state === 'ENDED' ? 'bg-gray-100 text-gray-800' :
                          conv.state === 'AWAITING_PAYMENT' ? 'bg-yellow-100 text-yellow-800' :
                          conv.state === 'CONFIRMING' ? 'bg-blue-100 text-blue-800' :
                          'bg-gray-100 text-gray-800'
                        }`}>
                          {conv.state.replace('_', ' ')}
                        </span>
                        {conv.last_message_at && (
                          <span className="text-xs text-gray-400">
                            {new Date(conv.last_message_at).toLocaleDateString()}
                          </span>
                        )}
                      </div>
                    </div>
                    <div className="mt-3 pt-3 border-t border-gray-100 flex justify-between items-center">
                      <span className="text-xs text-gray-400">
                        ID: {conv.id.slice(0, 8)}...
                      </span>
                      <button 
                        onClick={() => window.open(`/dashboard/conversation/${conv.id}`, '_blank')}
                        className="text-xs text-indigo-600 hover:text-indigo-800 font-medium"
                      >
                        View Details →
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  )
}