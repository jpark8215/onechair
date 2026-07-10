import { useState, useEffect } from 'react'
import { supabase } from '../supabase'
import { useNavigate } from 'react-router-dom'
import {
  apiGet,
  apiPatch,
  API_URL,
  type Appointment,
  type SetupStatus,
  type ServiceItem,
  type StylistProfile,
} from '../lib/api'

type Tab = 'appointments' | 'setup'

export default function Dashboard() {
  const [tab, setTab] = useState<Tab>('setup')
  const [appointments, setAppointments] = useState<Appointment[]>([])
  const [setupStatus, setSetupStatus] = useState<SetupStatus | null>(null)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const navigate = useNavigate()

  // Settings form state
  const [locationCity, setLocationCity] = useState('')
  const [businessZip, setBusinessZip] = useState('')
  const [serviceRadius, setServiceRadius] = useState(30)
  const [depositDollars, setDepositDollars] = useState(20)
  const [frontOfficeNumber, setFrontOfficeNumber] = useState('')
  const [twilioSid, setTwilioSid] = useState('')
  const [twilioToken, setTwilioToken] = useState('')
  const [twilioMessagingSid, setTwilioMessagingSid] = useState('')
  const [serviceName, setServiceName] = useState('')
  const [services, setServices] = useState<ServiceItem[]>([])

  useEffect(() => {
    loadDashboard()
  }, [])

  const loadDashboard = async () => {
    setLoading(true)
    setError('')
    try {
      const { data: { session } } = await supabase.auth.getSession()
      if (!session) {
        navigate('/login')
        return
      }

      try {
        const status = await apiGet<SetupStatus>('/api/stylists/me/setup-status')
        setSetupStatus(status)
        populateSettingsForm(status.profile)
        if (status.checks.ready_for_bookings) {
          setTab('appointments')
        }
      } catch {
        navigate('/onboarding')
        return
      }

      const apptData = await apiGet<{ appointments: Appointment[] }>('/api/appointments')
      setAppointments(apptData.appointments || [])
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to load dashboard')
    } finally {
      setLoading(false)
    }
  }

  const populateSettingsForm = (profile: StylistProfile) => {
    setLocationCity(profile.location_city || '')
    setBusinessZip(profile.business_zip || '')
    setServiceRadius(profile.service_radius_miles || 30)
    setDepositDollars((profile.default_deposit_amount || 0) / 100)
    setFrontOfficeNumber(profile.front_office_number || '')
    setServices(profile.services || [])
  }

  const handleLogout = async () => {
    await supabase.auth.signOut()
    navigate('/login')
  }

  const handleConnectStripe = async () => {
    const data = await apiGet<{ oauth_url: string }>('/api/auth/stripe/oauth-url')
    window.location.href = data.oauth_url
  }

  const handleConnectGoogle = async () => {
    const data = await apiGet<{ oauth_url: string }>('/api/auth/google/oauth-url')
    window.location.href = data.oauth_url
  }

  const handleSaveLocation = async () => {
    setSaving(true)
    setError('')
    setSuccess('')
    try {
      await apiPatch('/api/stylists/me', {
        location_city: locationCity,
        business_zip: businessZip,
        service_radius_miles: serviceRadius,
        default_deposit_amount: Math.round(depositDollars * 100),
        front_office_number: frontOfficeNumber || null,
      })
      setSuccess('Location settings saved')
      await loadDashboard()
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to save')
    } finally {
      setSaving(false)
    }
  }

  const handleSaveTwilio = async () => {
    setSaving(true)
    setError('')
    setSuccess('')
    try {
      await apiPatch('/api/stylists/me/twilio', {
        account_sid: twilioSid,
        auth_token: twilioToken,
        messaging_service_sid: twilioMessagingSid || null,
      })
      setTwilioSid('')
      setTwilioToken('')
      setSuccess('Twilio credentials saved')
      await loadDashboard()
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to save Twilio credentials')
    } finally {
      setSaving(false)
    }
  }

  const addService = () => {
    if (!serviceName.trim()) return
    setServices([...services, { name: serviceName.trim(), duration_minutes: 60 }])
    setServiceName('')
  }

  const removeService = (index: number) => {
    setServices(services.filter((_, i) => i !== index))
  }

  const handleSaveServices = async () => {
    setSaving(true)
    setError('')
    setSuccess('')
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

  if (loading) {
    return <div className="p-8">Loading...</div>
  }

  const profile = setupStatus?.profile
  const checks = setupStatus?.checks
  const webhookUrl = profile ? `${API_URL}${profile.sms_webhook_url}` : ''

  return (
    <div className="min-h-screen bg-gray-50">
      <nav className="bg-white shadow">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex justify-between h-16">
            <div className="flex items-center gap-8">
              <h1 className="text-xl font-bold">OneChair</h1>
              <div className="flex gap-4">
                <button
                  onClick={() => setTab('setup')}
                  className={`text-sm font-medium ${tab === 'setup' ? 'text-indigo-600' : 'text-gray-500'}`}
                >
                  Setup
                </button>
                <button
                  onClick={() => setTab('appointments')}
                  className={`text-sm font-medium ${tab === 'appointments' ? 'text-indigo-600' : 'text-gray-500'}`}
                >
                  Appointments
                </button>
              </div>
            </div>
            <div className="flex items-center">
              <button
                onClick={handleLogout}
                className="px-4 py-2 bg-gray-200 text-gray-700 rounded-md hover:bg-gray-300"
              >
                Logout
              </button>
            </div>
          </div>
        </div>
      </nav>

      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {error && (
          <div className="mb-4 bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded">{error}</div>
        )}
        {success && (
          <div className="mb-4 bg-green-50 border border-green-200 text-green-700 px-4 py-3 rounded">{success}</div>
        )}

        {tab === 'setup' && checks && profile && (
          <div className="space-y-6">
            <div>
              <h2 className="text-2xl font-bold text-gray-900">Dashboard setup</h2>
              <p className="text-gray-600">Configure everything clients need to book via SMS.</p>
            </div>

            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              <SetupCard title="Profile" done={checks.profile_complete} />
              <SetupCard title="Location geocoded" done={checks.location_geocoded} />
              <SetupCard title="Services" done={checks.services_configured} />
              <SetupCard title="Twilio SMS" done={checks.twilio_configured} />
              <SetupCard title="Stripe payments" done={checks.stripe_connected} />
              <SetupCard title="Google Calendar" done={checks.google_calendar_connected} optional />
            </div>

            {!checks.ready_for_bookings && (
              <div className="bg-yellow-50 border border-yellow-200 text-yellow-800 px-4 py-3 rounded">
                Complete profile, location, services, Twilio, and Stripe to start accepting bookings.
              </div>
            )}

            <div className="bg-white shadow rounded-lg p-6">
              <h3 className="text-lg font-semibold mb-4">Location & service area</h3>
              <p className="text-sm text-gray-500 mb-4">
                Clients text their ZIP code during booking. Distance is calculated from your business ZIP.
              </p>
              <div className="grid gap-4 sm:grid-cols-2 mb-4">
                <input
                  value={locationCity}
                  onChange={(e) => setLocationCity(e.target.value)}
                  placeholder="City"
                  className="px-3 py-2 border border-gray-300 rounded-md"
                />
                <input
                  value={businessZip}
                  onChange={(e) => setBusinessZip(e.target.value.replace(/\D/g, '').slice(0, 5))}
                  placeholder="Business ZIP"
                  className="px-3 py-2 border border-gray-300 rounded-md"
                />
                <input
                  type="number"
                  value={serviceRadius}
                  onChange={(e) => setServiceRadius(Number(e.target.value))}
                  placeholder="Service radius (miles)"
                  className="px-3 py-2 border border-gray-300 rounded-md"
                />
                <input
                  type="number"
                  value={depositDollars}
                  onChange={(e) => setDepositDollars(Number(e.target.value))}
                  placeholder="Deposit ($)"
                  className="px-3 py-2 border border-gray-300 rounded-md"
                />
              </div>
              <button
                onClick={handleSaveLocation}
                disabled={saving}
                className="px-4 py-2 bg-indigo-600 text-white rounded-md hover:bg-indigo-700 disabled:opacity-50"
              >
                Save location settings
              </button>
            </div>

            <div className="bg-white shadow rounded-lg p-6">
              <h3 className="text-lg font-semibold mb-4">Services</h3>
              <p className="text-sm text-gray-500 mb-4">
                Manage the services clients can book.
              </p>
              <div className="flex gap-2 mb-3">
                <input
                  value={serviceName}
                  onChange={(e) => setServiceName(e.target.value)}
                  className="flex-1 px-3 py-2 border border-gray-300 rounded-md"
                  placeholder="e.g. Haircut, Gel manicure"
                  onKeyDown={(e) => e.key === 'Enter' && (e.preventDefault(), addService())}
                />
                <button
                  type="button"
                  onClick={addService}
                  className="px-4 py-2 bg-gray-100 text-gray-700 rounded-md hover:bg-gray-200"
                >
                  Add
                </button>
              </div>
              {services.length > 0 ? (
                <ul className="space-y-2 mb-4">
                  {services.map((service, index) => (
                    <li key={index} className="flex justify-between items-center bg-gray-50 px-3 py-2 rounded">
                      <span>{service.name}</span>
                      <button type="button" onClick={() => removeService(index)} className="text-red-600 text-sm">
                        Remove
                      </button>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-sm text-gray-500 mb-4">No services configured yet.</p>
              )}
              <button
                onClick={handleSaveServices}
                disabled={saving}
                className="px-4 py-2 bg-indigo-600 text-white rounded-md hover:bg-indigo-700 disabled:opacity-50"
              >
                Save services
              </button>
            </div>

            <div className="bg-white shadow rounded-lg p-6">
              <h3 className="text-lg font-semibold mb-4">Twilio SMS</h3>
              <p className="text-sm text-gray-500 mb-4">
                Connect your Twilio account. Set this webhook URL on your Twilio number or messaging service:
              </p>
              <code className="block bg-gray-100 p-3 rounded text-sm break-all mb-4">{webhookUrl}</code>
              <div className="grid gap-4 sm:grid-cols-2 mb-4">
                <input
                  value={twilioSid}
                  onChange={(e) => setTwilioSid(e.target.value)}
                  placeholder="Account SID"
                  className="px-3 py-2 border border-gray-300 rounded-md"
                />
                <input
                  value={twilioToken}
                  onChange={(e) => setTwilioToken(e.target.value)}
                  placeholder="Auth Token"
                  type="password"
                  className="px-3 py-2 border border-gray-300 rounded-md"
                />
                <input
                  value={twilioMessagingSid}
                  onChange={(e) => setTwilioMessagingSid(e.target.value)}
                  placeholder="Messaging Service SID (optional)"
                  className="px-3 py-2 border border-gray-300 rounded-md"
                />
                <input
                  value={frontOfficeNumber}
                  onChange={(e) => setFrontOfficeNumber(e.target.value)}
                  placeholder="Twilio phone number (+1...)"
                  className="px-3 py-2 border border-gray-300 rounded-md"
                />
              </div>
              <button
                onClick={handleSaveTwilio}
                disabled={saving || !twilioSid || !twilioToken}
                className="px-4 py-2 bg-indigo-600 text-white rounded-md hover:bg-indigo-700 disabled:opacity-50"
              >
                Save Twilio credentials
              </button>
            </div>

            <div className="grid gap-6 sm:grid-cols-2">
              <div className="bg-white shadow rounded-lg p-6">
                <h3 className="text-lg font-semibold mb-2">Stripe Connect</h3>
                <p className="text-sm text-gray-500 mb-4">Collect appointment deposits from clients.</p>
                {profile.stripe_onboarded ? (
                  <span className="text-green-600 font-medium">Connected</span>
                ) : (
                  <button
                    onClick={handleConnectStripe}
                    className="px-4 py-2 bg-purple-600 text-white rounded-md hover:bg-purple-700"
                  >
                    Connect Stripe
                  </button>
                )}
              </div>

              <div className="bg-white shadow rounded-lg p-6">
                <h3 className="text-lg font-semibold mb-2">Google Calendar</h3>
                <p className="text-sm text-gray-500 mb-4">Check availability and create events on booking.</p>
                {profile.google_calendar_connected ? (
                  <span className="text-green-600 font-medium">Connected</span>
                ) : (
                  <button
                    onClick={handleConnectGoogle}
                    className="px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700"
                  >
                    Connect Google Calendar
                  </button>
                )}
              </div>
            </div>
          </div>
        )}

        {tab === 'appointments' && (
          <div>
            <div className="mb-8">
              <h2 className="text-2xl font-bold text-gray-900">Appointments</h2>
              <p className="text-gray-600">Bookings confirmed via SMS</p>
            </div>

            {appointments.length === 0 ? (
              <div className="text-center py-12 bg-white rounded-lg shadow">
                <p className="text-gray-500">No appointments yet</p>
                <p className="text-sm text-gray-400 mt-2">They appear here after clients complete SMS booking and payment</p>
              </div>
            ) : (
              <div className="bg-white shadow rounded-lg overflow-hidden">
                <table className="min-w-full divide-y divide-gray-200">
                  <thead className="bg-gray-50">
                    <tr>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Client</th>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Service</th>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Date & Time</th>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Status</th>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Deposit</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-200">
                    {appointments.map((appointment) => (
                      <tr key={appointment.id}>
                        <td className="px-6 py-4">
                          <div className="text-sm font-medium">{appointment.client_name}</div>
                          <div className="text-sm text-gray-500">{appointment.client_phone}</div>
                        </td>
                        <td className="px-6 py-4 text-sm">{appointment.service_description}</td>
                        <td className="px-6 py-4 text-sm">{new Date(appointment.start_time).toLocaleString()}</td>
                        <td className="px-6 py-4">
                          <span className={`px-2 py-1 text-xs rounded-full ${
                            appointment.status === 'confirmed' ? 'bg-green-100 text-green-800' : 'bg-yellow-100 text-yellow-800'
                          }`}>
                            {appointment.status}
                          </span>
                        </td>
                        <td className="px-6 py-4 text-sm">${appointment.deposit_amount}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  )
}

function SetupCard({ title, done, optional }: { title: string; done: boolean; optional?: boolean }) {
  return (
    <div className={`p-4 rounded-lg border ${done ? 'border-green-200 bg-green-50' : 'border-gray-200 bg-white'}`}>
      <div className="flex items-center justify-between">
        <span className="font-medium text-gray-900">{title}</span>
        <span className={`text-sm ${done ? 'text-green-600' : optional ? 'text-gray-400' : 'text-amber-600'}`}>
          {done ? 'Done' : optional ? 'Optional' : 'Required'}
        </span>
      </div>
    </div>
  )
}
