import { useState } from 'react'
import type { ServiceItem } from '../types'

interface SettingsFormProps {
  locationCity: string
  setLocationCity: (value: string) => void
  businessZip: string
  setBusinessZip: (value: string) => void
  serviceRadius: number
  setServiceRadius: (value: number) => void
  depositDollars: number
  setDepositDollars: (value: number) => void
  botName: string
  setBotName: (value: string) => void
  services: ServiceItem[]
  setServices: (services: ServiceItem[]) => void
  saving: boolean
  onSaveSettings: () => void
  onSaveServices: () => void
}

export default function SettingsForm({
  locationCity,
  setLocationCity,
  businessZip,
  setBusinessZip,
  serviceRadius,
  setServiceRadius,
  depositDollars,
  setDepositDollars,
  botName,
  setBotName,
  services,
  setServices,
  saving,
  onSaveSettings,
  onSaveServices
}: SettingsFormProps) {
  const [serviceName, setServiceName] = useState('')
  const [serviceDuration, setServiceDuration] = useState(60)
  const [servicePrice, setServicePrice] = useState('')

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

  return (
    <div className="bg-white shadow rounded-lg p-6 space-y-6">
      {/* Basic info */}
      <section>
        <h2 className="text-base font-semibold text-gray-900 mb-3">Location & Settings</h2>
        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <label className="block text-xs text-gray-500 mb-1">City</label>
            <input value={locationCity} onChange={(e) => setLocationCity(e.target.value)}
              className="w-full px-3 py-2 border border-gray-300 rounded-md text-sm" placeholder="Chicago" />
          </div>
          <div>
            <label className="block text-xs text-gray-500 mb-1">Business ZIP</label>
            <input value={businessZip} onChange={(e) => setBusinessZip(e.target.value.replace(/\D/g, '').slice(0, 5))}
              className="w-full px-3 py-2 border border-gray-300 rounded-md text-sm" placeholder="60601" maxLength={5} />
          </div>
          <div>
            <label className="block text-xs text-gray-500 mb-1">Service Radius (miles)</label>
            <input type="number" value={serviceRadius} onChange={(e) => setServiceRadius(Number(e.target.value))}
              className="w-full px-3 py-2 border border-gray-300 rounded-md text-sm" />
          </div>
          <div>
            <label className="block text-xs text-gray-500 mb-1">Default Deposit ($)</label>
            <input type="number" value={depositDollars} onChange={(e) => setDepositDollars(Number(e.target.value))}
              className="w-full px-3 py-2 border border-gray-300 rounded-md text-sm" />
          </div>
          <div className="sm:col-span-2">
            <label className="block text-xs text-gray-500 mb-1">Bot Name</label>
            <input value={botName} onChange={(e) => setBotName(e.target.value)}
              className="w-full px-3 py-2 border border-gray-300 rounded-md text-sm" placeholder="Sarah's Assistant" />
          </div>
        </div>
        <button onClick={onSaveSettings} disabled={saving}
          className="mt-4 px-4 py-2 bg-indigo-600 text-white rounded-md text-sm hover:bg-indigo-700 disabled:opacity-50">
          {saving ? 'Saving...' : 'Save Settings'}
        </button>
      </section>

      {/* Services */}
      <section>
        <h2 className="text-base font-semibold text-gray-900 mb-3">Services</h2>
        <div className="grid gap-2 sm:grid-cols-4 mb-2">
          <input value={serviceName} onChange={(e) => setServiceName(e.target.value)}
            className="px-3 py-2 border border-gray-300 rounded-md text-sm" placeholder="Service name"
            onKeyDown={(e) => e.key === 'Enter' && (e.preventDefault(), addService())} />
          <input type="number" value={serviceDuration} onChange={(e) => setServiceDuration(Number(e.target.value))}
            className="px-3 py-2 border border-gray-300 rounded-md text-sm" placeholder="Duration (min)" />
          <input value={servicePrice} onChange={(e) => setServicePrice(e.target.value)}
            className="px-3 py-2 border border-gray-300 rounded-md text-sm" placeholder="Price ($ optional)" />
          <button type="button" onClick={addService}
            className="px-4 py-2 bg-gray-100 text-gray-700 rounded-md text-sm hover:bg-gray-200">
            Add service
          </button>
        </div>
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
        <button onClick={onSaveServices} disabled={saving}
          className="mt-4 px-4 py-2 bg-indigo-600 text-white rounded-md text-sm hover:bg-indigo-700 disabled:opacity-50">
          {saving ? 'Saving...' : 'Save Services'}
        </button>
      </section>
    </div>
  )
}