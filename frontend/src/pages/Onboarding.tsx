import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { supabase } from '../supabase'
import { apiPost, type ServiceItem } from '../lib/api'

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
  const [serviceRadius, setServiceRadius] = useState(30)
  const [depositDollars, setDepositDollars] = useState(20)
  const [serviceName, setServiceName] = useState('')
  const [services, setServices] = useState<ServiceItem[]>([])

  const addService = () => {
    if (!serviceName.trim()) return
    setServices([...services, { name: serviceName.trim(), duration_minutes: 60 }])
    setServiceName('')
  }

  const removeService = (index: number) => {
    setServices(services.filter((_, i) => i !== index))
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setLoading(true)
    setError('')

    try {
      await apiPost('/api/stylists/me', {
        name,
        phone,
        location_city: locationCity,
        business_zip: businessZip,
        timezone,
        service_radius_miles: serviceRadius,
        default_deposit_amount: Math.round(depositDollars * 100),
        services,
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
      <div className="max-w-2xl mx-auto">
        <div className="mb-8">
          <h1 className="text-3xl font-bold text-gray-900">Set up your profile</h1>
          <p className="mt-2 text-gray-600">
            Tell us about your business. You can connect Twilio, Stripe, and Google Calendar from the dashboard next.
          </p>
        </div>

        {error && (
          <div className="mb-6 bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="bg-white shadow rounded-lg p-6 space-y-6">
          <section>
            <h2 className="text-lg font-semibold text-gray-900 mb-4">Basic info</h2>
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Your name</label>
                <input
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  className="w-full px-3 py-2 border border-gray-300 rounded-md"
                  placeholder="Jane Smith"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Phone</label>
                <input
                  required
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  className="w-full px-3 py-2 border border-gray-300 rounded-md"
                  placeholder="+15551234567"
                />
              </div>
            </div>
          </section>

          <section>
            <h2 className="text-lg font-semibold text-gray-900 mb-4">Service area</h2>
            <p className="text-sm text-gray-500 mb-4">
              Clients will text their ZIP code when booking. We compare it to your business location to calculate distance.
            </p>
            <div className="grid gap-4 sm:grid-cols-3">
              <div className="sm:col-span-2">
                <label className="block text-sm font-medium text-gray-700 mb-1">City</label>
                <input
                  required
                  value={locationCity}
                  onChange={(e) => setLocationCity(e.target.value)}
                  className="w-full px-3 py-2 border border-gray-300 rounded-md"
                  placeholder="Chicago"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Business ZIP</label>
                <input
                  required
                  pattern="\d{5}"
                  maxLength={5}
                  value={businessZip}
                  onChange={(e) => setBusinessZip(e.target.value.replace(/\D/g, '').slice(0, 5))}
                  className="w-full px-3 py-2 border border-gray-300 rounded-md"
                  placeholder="60601"
                />
              </div>
            </div>
            <div className="grid gap-4 sm:grid-cols-2 mt-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Service radius (miles)</label>
                <input
                  type="number"
                  min={1}
                  max={200}
                  value={serviceRadius}
                  onChange={(e) => setServiceRadius(Number(e.target.value))}
                  className="w-full px-3 py-2 border border-gray-300 rounded-md"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Timezone</label>
                <select
                  value={timezone}
                  onChange={(e) => setTimezone(e.target.value)}
                  className="w-full px-3 py-2 border border-gray-300 rounded-md"
                >
                  <option value="America/New_York">Eastern</option>
                  <option value="America/Chicago">Central</option>
                  <option value="America/Denver">Mountain</option>
                  <option value="America/Los_Angeles">Pacific</option>
                </select>
              </div>
            </div>
          </section>

          <section>
            <h2 className="text-lg font-semibold text-gray-900 mb-4">Services</h2>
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
              <ul className="space-y-2">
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
              <p className="text-sm text-gray-500">Add at least one service clients can book.</p>
            )}
          </section>

          <section>
            <h2 className="text-lg font-semibold text-gray-900 mb-4">Booking deposit</h2>
            <label className="block text-sm font-medium text-gray-700 mb-1">Default deposit ($)</label>
            <input
              type="number"
              min={0}
              step={1}
              value={depositDollars}
              onChange={(e) => setDepositDollars(Number(e.target.value))}
              className="w-full sm:w-48 px-3 py-2 border border-gray-300 rounded-md"
            />
          </section>

          <button
            type="submit"
            disabled={loading || services.length === 0}
            className="w-full py-3 bg-indigo-600 text-white rounded-md hover:bg-indigo-700 disabled:opacity-50"
          >
            {loading ? 'Creating profile...' : 'Continue to dashboard'}
          </button>
        </form>
      </div>
    </div>
  )
}
