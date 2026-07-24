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
  const [copied, setCopied] = useState(false)
  const navigate = useNavigate()

  // Settings form state
  const [locationCity, setLocationCity] = useState('')
  const [businessZip, setBusinessZip] = useState('')
  const [serviceRadius, setServiceRadius] = useState(30)
  const [depositDollars, setDepositDollars] = useState(20)
  const [botName, setBotName] = useState('')
  const [serviceName, setServiceName] = useState('')
  const [serviceDuration, setServiceDuration] = useState(60)
  const [servicePrice, setServicePrice] = useState('')
  const [services, setServices] = useState<ServiceItem[]>([])

  useEffect(() => { loadDashboard() }, [])

  useEffect(() => {
    const params = new URLSearchParams(window.location.search)
    if (params.get('connected') === 'stripe' || params.get('connected') === 'google') {
      loadDashboard()
      // Clean up URL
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
        if (status.checks.ready_for_bookings) setTab('appointments')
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
    const data = await apiGet<{ oauth_url: string }>('/api/auth/stripe/oauth-url')
    window.location.href = data.oauth_url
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

  const addService = () => {
    if (!serviceName.trim()) return
    setServices([...services, {
      name: serviceName.trim(),
      duration_minutes: serviceDuration,
      price_cents: servicePrice ? Math.round(parseFloat(servicePrice) * 100) : undefined,
    }])
    setServiceName('')
    setServiceDuration(60)
    setServicePrice('')
  }

  const removeService = (index: number) => setServices(services.filter((_, i) => i !== index))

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

  const copyBookingLink = () => {
    const url = bookingUrl
    if (!url) return
    navigator.clipboard.writeText(url).then(() => {
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    })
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
            {/* Booking link card */}
            {bookingUrl && (
              <div className="bg-indigo-50 border border-indigo-200 rounded-lg p-5">
                <h3 className="font-semibold text-indigo-900 mb-1">Your booking link</h3>
                <p className="text-sm text-indigo-700 mb-3">Share this on Instagram, Google Business, or anywhere clients can tap it.</p>
                <div className="flex gap-2 items-center">
                  <code className="flex-1 bg-white border border-indigo-200 rounded px-3 py-2 text-sm text-indigo-800 break-all">
                    {bookingUrl}
                  </code>
                  <button onClick={copyBookingLink}
                    className="px-3 py-2 bg-indigo-600 text-white rounded text-sm hover:bg-indigo-700 whitespace-nowrap">
                    {copied ? 'Copied!' : 'Copy'}
                  </button>
                  <a href={bookingUrl} target="_blank" rel="noopener"
                    className="px-3 py-2 bg-white border border-indigo-300 text-indigo-700 rounded text-sm hover:bg-indigo-50 whitespace-nowrap">
                    Preview
                  </a>
                </div>
              </div>
            )}

            {/* Setup checklist */}
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              <SetupCard title="Profile" done={checks.profile_complete} />
              <SetupCard title="Location" done={checks.location_geocoded} />
              <SetupCard title="Services" done={checks.services_configured} />
              <SetupCard title="Stripe payments" done={checks.stripe_connected} />
              <SetupCard title="Google Calendar" done={checks.google_calendar_connected} optional />
            </div>

            {!checks.ready_for_bookings && (
              <div className="bg-yellow-50 border border-yellow-200 text-yellow-800 px-4 py-3 rounded text-sm">
                Complete profile, location, services, and Stripe to start accepting bookings.
              </div>
            )}

            {/* Bot name */}
            <div className="bg-white shadow rounded-lg p-6">
              <h3 className="text-lg font-semibold mb-1">AI assistant name</h3>
              <p className="text-sm text-gray-500 mb-4">This is what clients see in the chat widget. Auto-generated from your name — feel free to change it.</p>
              <input
                value={botName}
                onChange={(e) => setBotName(e.target.value)}
                placeholder="e.g. Sarah's Snappy Gem"
                className="w-full sm:w-80 px-3 py-2 border border-gray-300 rounded-md text-sm mb-4"
              />
            </div>

            {/* Location */}
            <div className="bg-white shadow rounded-lg p-6">
              <h3 className="text-lg font-semibold mb-4">Location & booking settings</h3>
              <div className="grid gap-4 sm:grid-cols-2 mb-4">
                <input value={locationCity} onChange={(e) => setLocationCity(e.target.value)}
                  placeholder="City" className="px-3 py-2 border border-gray-300 rounded-md text-sm" />
                <input value={businessZip}
                  onChange={(e) => setBusinessZip(e.target.value.replace(/\D/g, '').slice(0, 5))}
                  placeholder="Business ZIP" className="px-3 py-2 border border-gray-300 rounded-md text-sm" />
                <div>
                  <label className="block text-xs text-gray-500 mb-1">Service radius (miles)</label>
                  <input type="number" value={serviceRadius} onChange={(e) => setServiceRadius(Number(e.target.value))}
                    className="w-full px-3 py-2 border border-gray-300 rounded-md text-sm" />
                </div>
                <div>
                  <label className="block text-xs text-gray-500 mb-1">Default deposit ($)</label>
                  <input type="number" min={0} value={depositDollars} onChange={(e) => setDepositDollars(Number(e.target.value))}
                    className="w-full px-3 py-2 border border-gray-300 rounded-md text-sm" />
                </div>
              </div>
              <button onClick={handleSaveSettings} disabled={saving}
                className="px-4 py-2 bg-indigo-600 text-white rounded-md text-sm hover:bg-indigo-700 disabled:opacity-50">
                Save settings
              </button>
            </div>

            {/* Services */}
            <div className="bg-white shadow rounded-lg p-6">
              <h3 className="text-lg font-semibold mb-4">Services</h3>
              <div className="grid gap-2 sm:grid-cols-3 mb-2">
                <input value={serviceName} onChange={(e) => setServiceName(e.target.value)}
                  placeholder="Service name" className="px-3 py-2 border border-gray-300 rounded-md text-sm"
                  onKeyDown={(e) => e.key === 'Enter' && (e.preventDefault(), addService())} />
                <input type="number" value={serviceDuration} onChange={(e) => setServiceDuration(Number(e.target.value))}
                  placeholder="Duration (min)" className="px-3 py-2 border border-gray-300 rounded-md text-sm" />
                <input value={servicePrice} onChange={(e) => setServicePrice(e.target.value)}
                  placeholder="Price ($ optional)" className="px-3 py-2 border border-gray-300 rounded-md text-sm" />
              </div>
              <button type="button" onClick={addService}
                className="mb-4 px-4 py-2 bg-gray-100 text-gray-700 rounded-md text-sm hover:bg-gray-200">
                Add service
              </button>
              {services.length > 0 ? (
                <ul className="space-y-2 mb-4">
                  {services.map((s, i) => (
                    <li key={i} className="flex justify-between items-center bg-gray-50 px-3 py-2 rounded text-sm">
                      <span>
                        {s.name}
                        <span className="text-gray-400 ml-2">{s.duration_minutes} min</span>
                        {s.price_cents != null && (
                          <span className="text-gray-400 ml-2">${(s.price_cents / 100).toFixed(0)}</span>
                        )}
                      </span>
                      <button onClick={() => removeService(i)} className="text-red-500 text-xs">Remove</button>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-sm text-gray-400 mb-4">No services yet.</p>
              )}
              <button onClick={handleSaveServices} disabled={saving}
                className="px-4 py-2 bg-indigo-600 text-white rounded-md text-sm hover:bg-indigo-700 disabled:opacity-50">
                Save services
              </button>
            </div>

            {/* Integrations */}
            <div className="grid gap-6 sm:grid-cols-2">
              <div className="bg-white shadow rounded-lg p-6">
                <h3 className="font-semibold mb-1">Stripe Connect</h3>
                <p className="text-sm text-gray-500 mb-4">
                  Collect appointment deposits. OneChair takes a {' '}
                  <span className="font-medium">10% platform fee</span> per transaction.
                </p>
                {profile.stripe_onboarded ? (
                  <span className="text-green-600 text-sm font-medium">✓ Connected</span>
                ) : (
                  <button onClick={handleConnectStripe}
                    className="px-4 py-2 bg-purple-600 text-white rounded-md text-sm hover:bg-purple-700">
                    Connect Stripe
                  </button>
                )}
              </div>

              <div className="bg-white shadow rounded-lg p-6">
                <h3 className="font-semibold mb-1">Google Calendar</h3>
                <p className="text-sm text-gray-500 mb-4">Check availability and add bookings automatically. Optional but recommended.</p>
                {profile.google_calendar_connected ? (
                  <span className="text-green-600 text-sm font-medium">✓ Connected</span>
                ) : (
                  <button onClick={handleConnectGoogle}
                    className="px-4 py-2 bg-blue-600 text-white rounded-md text-sm hover:bg-blue-700">
                    Connect Google Calendar
                  </button>
                )}
              </div>
            </div>
          </>
        )}

        {tab === 'appointments' && (
          <div>
            <h2 className="text-2xl font-bold text-gray-900 mb-2">Appointments</h2>
            <p className="text-gray-500 text-sm mb-6">Bookings confirmed via chat widget</p>
            {appointments.length === 0 ? (
              <div className="text-center py-12 bg-white rounded-lg shadow">
                <p className="text-gray-500">No appointments yet</p>
                <p className="text-xs text-gray-400 mt-1">They appear here after clients complete the chat booking and pay the deposit</p>
              </div>
            ) : (
              <div className="bg-white shadow rounded-lg overflow-hidden">
                <table className="min-w-full divide-y divide-gray-200">
                  <thead className="bg-gray-50">
                    <tr>
                      {['Client', 'Service', 'Date & Time', 'Status', 'Deposit'].map((h) => (
                        <th key={h} className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-200">
                    {appointments.map((a) => (
                      <tr key={a.id}>
                        <td className="px-6 py-4">
                          <div className="text-sm font-medium">{a.client_name}</div>
                          <div className="text-xs text-gray-400">{a.client_phone}</div>
                        </td>
                        <td className="px-6 py-4 text-sm">{a.service_description}</td>
                        <td className="px-6 py-4 text-sm">{new Date(a.start_time).toLocaleString()}</td>
                        <td className="px-6 py-4">
                          <span className={`px-2 py-1 text-xs rounded-full ${a.status === 'confirmed' ? 'bg-green-100 text-green-800' : 'bg-yellow-100 text-yellow-800'}`}>
                            {a.status}
                          </span>
                        </td>
                        <td className="px-6 py-4 text-sm">${a.deposit_amount}</td>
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
        <span className="font-medium text-gray-900 text-sm">{title}</span>
        <span className={`text-xs ${done ? 'text-green-600' : optional ? 'text-gray-400' : 'text-amber-600'}`}>
          {done ? '✓ Done' : optional ? 'Optional' : 'Required'}
        </span>
      </div>
    </div>
  )
}
