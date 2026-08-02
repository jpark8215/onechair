import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { supabase } from '../../supabase'
import { apiPost } from '../../hooks/useApi'
import type { ServiceItem } from '../../types'

export default function Onboarding() {
  const navigate = useNavigate()
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    supabase.auth.getSession().then(({ data: { session } }) => {
      if (!session) navigate('/login')
    })
  }, [navigate])

  const [name, setName] = useState('')
  const [phone, setPhone] = useState('')
  const [locationCity, setLocationCity] = useState('')
  const [businessZip, setBusinessZip] = useState('')
  const [timezone, setTimezone] = useState('America/Chicago')
  const [serviceName, setServiceName] = useState('')
  const [serviceDuration, setServiceDuration] = useState(60)
  const [servicePrice, setServicePrice] = useState('')
  const [services, setServices] = useState<ServiceItem[]>([])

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

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (services.length === 0) { setError('Add at least one service.'); return }
    setLoading(true)
    setError('')
    try {
      await apiPost('/api/stylists/me', {
        name,
        phone,
        location_city: locationCity,
        business_zip: businessZip,
        timezone,
        services,
        service_radius_miles: 30,
        default_deposit_amount: 2000,
      })
      navigate('/dashboard')
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to create profile')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-gray-50 py-12 px-4">
      <div className="max-w-xl mx-auto">
        <div className="mb-8">
          <h1 className="text-3xl font-bold text-gray-900">Set up your profile</h1>
          <p className="mt-2 text-gray-500 text-sm">
            This takes about 2 minutes. You can connect Stripe and Google Calendar from the dashboard next.
          </p>
        </div>

        {error && (
          <div className="mb-4 bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded text-sm">{error}</div>
        )}

        <form onSubmit={handleSubmit} className="bg-white shadow rounded-lg p-6 space-y-6">
          {/* Basic info */}
          <section>
            <h2 className="text-base font-semibold text-gray-900 mb-3">About you</h2>
            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label className="block text-xs text-gray-500 mb-1">Your name</label>
                <input required value={name} onChange={(e) => setName(e.target.value)}
                  className="w-full px-3 py-2 border border-gray-300 rounded-md text-sm" placeholder="Jane Smith" />
              </div>
              <div>
                <label className="block text-xs text-gray-500 mb-1">Phone</label>
                <input required value={phone} onChange={(e) => setPhone(e.target.value)}
                  className="w-full px-3 py-2 border border-gray-300 rounded-md text-sm" placeholder="+15551234567" />
              </div>
            </div>
          </section>

          {/* Location */}
          <section>
            <h2 className="text-base font-semibold text-gray-900 mb-3">Location</h2>
            <div className="grid gap-3 sm:grid-cols-3">
              <div className="sm:col-span-2">
                <label className="block text-xs text-gray-500 mb-1">City</label>
                <input required value={locationCity} onChange={(e) => setLocationCity(e.target.value)}
                  className="w-full px-3 py-2 border border-gray-300 rounded-md text-sm" placeholder="Chicago" />
              </div>
              <div>
                <label className="block text-xs text-gray-500 mb-1">Business ZIP</label>
                <input required pattern="\d{5}" maxLength={5}
                  value={businessZip}
                  onChange={(e) => setBusinessZip(e.target.value.replace(/\D/g, '').slice(0, 5))}
                  className="w-full px-3 py-2 border border-gray-300 rounded-md text-sm" placeholder="60601" />
              </div>
            </div>
            <div className="mt-3">
              <label className="block text-xs text-gray-500 mb-1">Timezone</label>
              <select value={timezone} onChange={(e) => setTimezone(e.target.value)}
                className="px-3 py-2 border border-gray-300 rounded-md text-sm">
                <option value="America/New_York">Eastern</option>
                <option value="America/Chicago">Central</option>
                <option value="America/Denver">Mountain</option>
                <option value="America/Los_Angeles">Pacific</option>
              </select>
            </div>
          </section>

          {/* Services */}
          <section>
            <h2 className="text-base font-semibold text-gray-900 mb-3">Services</h2>
            <div className="grid gap-2 sm:grid-cols-3 mb-2">
              <input value={serviceName} onChange={(e) => setServiceName(e.target.value)}
                className="px-3 py-2 border border-gray-300 rounded-md text-sm" placeholder="Service name"
                onKeyDown={(e) => e.key === 'Enter' && (e.preventDefault(), addService())} />
              <input type="number" value={serviceDuration} onChange={(e) => setServiceDuration(Number(e.target.value))}
                className="px-3 py-2 border border-gray-300 rounded-md text-sm" placeholder="Duration (min)" />
              <input value={servicePrice} onChange={(e) => setServicePrice(e.target.value)}
                className="px-3 py-2 border border-gray-300 rounded-md text-sm" placeholder="Price ($ optional)" />
            </div>
            <button type="button" onClick={addService}
              className="mb-3 px-4 py-2 bg-gray-100 text-gray-700 rounded-md text-sm hover:bg-gray-200">
              Add service
            </button>
            {services.length > 0 ? (
              <ul className="space-y-1.5">
                {services.map((s, i) => (
                  <li key={i} className="flex justify-between items-center bg-gray-50 px-3 py-2 rounded text-sm">
                    <span>
                      {s.name}
                      <span className="text-gray-400 ml-2">{s.duration_minutes} min</span>
                      {s.price_cents != null && <span className="text-gray-400 ml-2">${(s.price_cents / 100).toFixed(0)}</span>}
                    </span>
                    <button type="button" onClick={() => removeService(i)} className="text-red-500 text-xs">Remove</button>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-xs text-gray-400">Add at least one service.</p>
            )}
          </section>

          <button type="submit" disabled={loading || services.length === 0}
            className="w-full py-3 bg-indigo-600 text-white rounded-md text-sm font-medium hover:bg-indigo-700 disabled:opacity-50">
            {loading ? 'Creating profile…' : 'Continue to dashboard →'}
          </button>
        </form>
      </div>
    </div>
  )
}
