import { useState, useEffect } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { format, parseISO, addDays, addHours, setHours, setMinutes, isAfter, isBefore } from 'date-fns'

type AppointmentDetails = {
  appointment_id: string
  client_name: string
  service_name: string
  stylist_name: string
  stylist_email: string
  start_time: string
  formatted_time: string
  status: string
  magic_link: string
  can_modify: boolean
  policy_message: string | null
  token_expired?: boolean
}

export default function BookingConfirmPage() {
  const { token } = useParams<{ token: string }>()
  const [appointment, setAppointment] = useState<AppointmentDetails | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [actionLoading, setActionLoading] = useState(false)
  const [actionError, setActionError] = useState('')
  const [actionSuccess, setActionSuccess] = useState('')
  const [showRescheduleForm, setShowRescheduleForm] = useState(false)
  const [newDate, setNewDate] = useState('')
  const [newHour, setNewHour] = useState('')
  const [newMinute, setNewMinute] = useState('')
  const navigate = useNavigate()

  // Generate time options
  const hours = Array.from({ length: 12 }, (_, i) => i + 9) // 9 AM to 8 PM
  const minutes = ['00', '15', '30', '45'] // 15-minute intervals

  useEffect(() => {
    loadAppointment()
  }, [token])

  const loadAppointment = async () => {
    if (!token) {
      setError('Invalid link: missing token')
      setLoading(false)
      return
    }

    try {
      const response = await fetch(`/api/booking/confirm/${token}`)
      if (!response.ok) {
        if (response.status === 401) {
          setError('This link has expired or is invalid. Please contact your stylist directly.')
        } else if (response.status === 404) {
          setError('Appointment not found. Please contact your stylist directly.')
        } else {
          setError('Failed to load appointment details. Please try again.')
        }
        return
      }
      const data = await response.json()
      setAppointment(data)
    } catch (err) {
      setError('Failed to load appointment details. Please try again.')
    } finally {
      setLoading(false)
    }
  }

  const handleCancel = async () => {
    if (!appointment || !token) return

    if (!confirm('Are you sure you want to cancel this appointment?')) {
      return
    }

    setActionLoading(true)
    setActionError('')
    setActionSuccess('')

    try {
      const response = await fetch(`/api/booking/confirm/${token}/cancel`, {
        method: 'POST',
      })

      if (!response.ok) {
        const errorData = await response.json()
        throw new Error(errorData.detail || 'Failed to cancel appointment')
      }

      setActionLoading(false)
      setActionSuccess('Appointment successfully cancelled!')
      // Update appointment status locally to show cancellation success
      // Don't reload since the token is now expired
      setAppointment({ ...appointment, status: 'cancelled' })
    } catch (err: any) {
      setActionError(err.message || 'Failed to cancel appointment')
      setActionLoading(false)
    }
  }

  const handleReschedule = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!appointment || !token || !newDate || !newHour || !newMinute) {
      setActionError('Please select date, hour, and minute')
      return
    }

    setActionLoading(true)
    setActionError('')
    setActionSuccess('')

    try {
      // Combine date and time into proper ISO format
      const combinedDateTime = new Date(`${newDate}T${newHour}:${newMinute}:00`)
      const isoDateTime = combinedDateTime.toISOString()

      const response = await fetch(`/api/booking/confirm/${token}/reschedule`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ new_start_time: isoDateTime }),
      })

      if (!response.ok) {
        const errorData = await response.json()
        throw new Error(errorData.detail || 'Failed to reschedule appointment')
      }

      const data = await response.json()
      setActionLoading(false)
      setShowRescheduleForm(false)
      setNewDate('')
      setNewHour('')
      setNewMinute('')
      setActionSuccess('Appointment successfully rescheduled!')
      
      // If the reschedule was successful, redirect to the new magic link
      if (data.new_magic_link) {
        const newToken = data.new_magic_link.split('/').pop()
        navigate(`/booking/confirm/${newToken}`, { replace: true })
      }
    } catch (err: any) {
      setActionError(err.message || 'Failed to reschedule appointment')
      setActionLoading(false)
    }
  }

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50">
        <div className="text-center">
          <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-indigo-600 mx-auto"></div>
          <p className="mt-4 text-gray-600">Loading appointment details...</p>
        </div>
      </div>
    )
  }

  if (error) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50 px-4">
        <div className="max-w-md w-full bg-white rounded-lg shadow-md p-6">
          <div className="text-center">
            <div className="mx-auto flex items-center justify-center h-12 w-12 rounded-full bg-red-100 mb-4">
              <svg className="h-6 w-6 text-red-600" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
              </svg>
            </div>
            <h2 className="text-xl font-semibold text-gray-900 mb-2">Link Error</h2>
            <p className="text-gray-600 mb-6">{error}</p>
            <p className="text-sm text-gray-500">
              If you need assistance, please contact your stylist directly.
            </p>
          </div>
        </div>
      </div>
    )
  }

  if (!appointment) {
    return null
  }

  const isCancelled = appointment.status === 'cancelled'
  const isCompleted = appointment.status === 'completed'

  return (
    <div className="min-h-screen bg-gray-50 py-8 px-4">
      <div className="max-w-2xl mx-auto">
        <div className="bg-white rounded-lg shadow-md overflow-hidden">
          {/* Header */}
          <div className="bg-indigo-600 px-6 py-4">
            <h1 className="text-2xl font-bold text-white">Appointment Details</h1>
          </div>

          {/* Content */}
          <div className="p-6">
            {/* Status Badge */}
            <div className="mb-6">
              <span className={`inline-flex items-center px-3 py-1 rounded-full text-sm font-medium ${
                isCancelled ? 'bg-red-100 text-red-800' :
                isCompleted ? 'bg-green-100 text-green-800' :
                appointment.status === 'confirmed' ? 'bg-green-100 text-green-800' :
                appointment.status === 'rescheduled' ? 'bg-blue-100 text-blue-800' :
                'bg-yellow-100 text-yellow-800'
              }`}>
                {appointment.status.charAt(0).toUpperCase() + appointment.status.slice(1)}
              </span>
            </div>

            {/* Appointment Info */}
            <div className="space-y-4 mb-6">
              <div>
                <label className="block text-sm font-medium text-gray-500">Service</label>
                <p className="text-lg font-semibold text-gray-900">{appointment.service_name}</p>
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-500">Stylist</label>
                <p className="text-lg font-semibold text-gray-900">{appointment.stylist_name}</p>
                <p className="text-sm text-gray-600">{appointment.stylist_email}</p>
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-500">Date & Time</label>
                <p className="text-lg font-semibold text-gray-900">{appointment.formatted_time}</p>
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-500">Client</label>
                <p className="text-lg font-semibold text-gray-900">{appointment.client_name}</p>
              </div>
            </div>

            {/* Policy Message */}
            {appointment.policy_message && (
              <div className="bg-yellow-50 border border-yellow-200 rounded-md p-4 mb-6">
                <div className="flex">
                  <div className="flex-shrink-0">
                    <svg className="h-5 w-5 text-yellow-400" viewBox="0 0 20 20" fill="currentColor">
                      <path fillRule="evenodd" d="M8.257 3.099c.765-1.36 2.722-1.36 3.486 0l5.58 9.92c.75 1.334-.213 2.98-1.742 2.98H4.42c-1.53 0-2.493-1.646-1.743-2.98l5.58-9.92zM11 13a1 1 0 11-2 0 1 1 0 012 0zm-1-8a1 1 0 00-1 1v3a1 1 0 002 0V6a1 1 0 00-1-1z" clipRule="evenodd" />
                    </svg>
                  </div>
                  <div className="ml-3">
                    <p className="text-sm text-yellow-800">{appointment.policy_message}</p>
                  </div>
                </div>
              </div>
            )}

            {/* Action Error */}
            {actionError && (
              <div className="bg-red-50 border border-red-200 rounded-md p-4 mb-6">
                <p className="text-sm text-red-800">{actionError}</p>
              </div>
            )}

            {/* Action Success */}
            {actionSuccess && (
              <div className="bg-green-50 border border-green-200 rounded-md p-4 mb-6">
                <p className="text-sm text-green-800">{actionSuccess}</p>
              </div>
            )}

            {/* Actions */}
            {!isCancelled && !isCompleted && appointment.can_modify && (
              <div className="flex flex-col sm:flex-row gap-3">
                <button
                  onClick={() => setShowRescheduleForm(!showRescheduleForm)}
                  disabled={actionLoading}
                  className="flex-1 bg-indigo-600 text-white px-4 py-2 rounded-md font-medium hover:bg-indigo-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
                >
                  {showRescheduleForm ? 'Cancel Reschedule' : 'Reschedule'}
                </button>
                <button
                  onClick={handleCancel}
                  disabled={actionLoading}
                  className="flex-1 bg-red-600 text-white px-4 py-2 rounded-md font-medium hover:bg-red-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
                >
                  {actionLoading ? 'Cancelling...' : 'Cancel Appointment'}
                </button>
              </div>
            )}

            {/* Reschedule Form */}
            {showRescheduleForm && (
              <form onSubmit={handleReschedule} className="mt-6 bg-gray-50 rounded-md p-4">
                <h3 className="text-lg font-medium text-gray-900 mb-4">Reschedule Appointment</h3>
                
                <div className="mb-4">
                  <label htmlFor="newDate" className="block text-sm font-medium text-gray-700 mb-2">
                    Select Date
                  </label>
                  <input
                    type="date"
                    id="newDate"
                    value={newDate}
                    onChange={(e) => setNewDate(e.target.value)}
                    min={format(new Date(), 'yyyy-MM-dd')}
                    required
                    className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  />
                </div>

                <div className="mb-4">
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    Select Time
                  </label>
                  <div className="flex gap-3">
                    <div className="flex-1">
                      <select
                        value={newHour}
                        onChange={(e) => setNewHour(e.target.value)}
                        required
                        className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-indigo-500"
                      >
                        <option value="">Hour</option>
                        {hours.map(hour => (
                          <option key={hour} value={hour}>
                            {hour > 12 ? hour - 12 : hour} {hour >= 12 ? 'PM' : 'AM'}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div className="flex-1">
                      <select
                        value={newMinute}
                        onChange={(e) => setNewMinute(e.target.value)}
                        required
                        className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-indigo-500"
                      >
                        <option value="">Minute</option>
                        {minutes.map(minute => (
                          <option key={minute} value={minute}>
                            {minute}
                          </option>
                        ))}
                      </select>
                    </div>
                  </div>
                  <p className="text-xs text-gray-500 mt-1">
                    Available: 9:00 AM - 8:00 PM (15-minute intervals)
                  </p>
                </div>

                <div className="flex gap-3">
                  <button
                    type="submit"
                    disabled={actionLoading}
                    className="flex-1 bg-indigo-600 text-white px-4 py-2 rounded-md font-medium hover:bg-indigo-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
                  >
                    {actionLoading ? 'Rescheduling...' : 'Confirm Reschedule'}
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setShowRescheduleForm(false)
                      setNewDate('')
                      setNewHour('')
                      setNewMinute('')
                      setActionError('')
                    }}
                    disabled={actionLoading}
                    className="flex-1 bg-gray-300 text-gray-700 px-4 py-2 rounded-md font-medium hover:bg-gray-400 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
                  >
                    Cancel
                  </button>
                </div>
              </form>
            )}

            {/* Info for cancelled/completed */}
            {(isCancelled || isCompleted) && (
              <div className="mt-6 text-center text-sm text-gray-500">
                {isCancelled && 'This appointment has been cancelled.'}
                {isCompleted && 'This appointment has been completed.'}
                {appointment.token_expired && (
                  <p className="mt-2 text-orange-600">
                    Note: This booking link has expired since the appointment was cancelled.
                  </p>
                )}
                <p className="mt-2">If you have any questions, please contact your stylist directly.</p>
              </div>
            )}
          </div>
        </div>

        {/* Footer */}
        <div className="mt-4 text-center text-sm text-gray-500">
          <p>Powered by OneChair</p>
        </div>
      </div>
    </div>
  )
}
