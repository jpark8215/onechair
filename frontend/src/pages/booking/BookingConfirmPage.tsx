import { useState, useEffect } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { format, parseISO, addDays, addHours, setHours, setMinutes, isAfter, isBefore } from 'date-fns'
import { Calendar, Clock, AlertTriangle, CheckCircle, X, ArrowRight, User } from 'lucide-react'

type AppointmentDetails = {
  appointment_id: string
  client_name: string
  service_name: string
  stylist_name: string
  stylist_email: string
  stylist_timezone?: string
  start_time: string
  formatted_time: string
  status: string
  magic_link: string
  can_modify: boolean
  can_cancel: boolean
  can_reschedule: boolean
  policy_message: string | null
  token_expired?: boolean
  refund_eligibility?: string
  hours_until_appointment?: number
}

export default function BookingConfirmPage() {
  const { token } = useParams<{ token: string }>()
  const [appointment, setAppointment] = useState<AppointmentDetails | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  
  const [actionLoading, setActionLoading] = useState(false)
  const [actionError, setActionError] = useState('')
  const [actionSuccess, setActionSuccess] = useState('')
  const [refundInfo, setRefundInfo] = useState<{ amount: number; reason: string } | null>(null)
  const [showRescheduleForm, setShowRescheduleForm] = useState(false)
  const [newDate, setNewDate] = useState('')
  const [newHour, setNewHour] = useState('')
  const [newMinute, setNewMinute] = useState('')
  const navigate = useNavigate()

  // Generate time options (9 AM to 9 PM)
  const hours = Array.from({ length: 13 }, (_, i) => i + 9) // 9 AM to 9 PM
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
        } else {
          setError('Failed to load appointment details')
        }
        setLoading(false)
        return
      }

      const data = await response.json()
      setAppointment(data)
      setLoading(false)
    } catch (err) {
      setError('Failed to load appointment details')
      setLoading(false)
    }
  }

  const handleCancel = async () => {
    if (!appointment || !token) return

    // Use backend refund eligibility information
    const hoursUntil = appointment.hours_until_appointment || 0
    const refundEligibility = appointment.refund_eligibility || 'no_refund'
    
    // Generate refund message based on backend policy
    let refundMessage = ""
    if (refundEligibility === 'full_refund') {
      refundMessage = "Full refund of your deposit will be processed."
    } else if (refundEligibility === 'partial_refund') {
      refundMessage = "50% refund of your deposit will be processed."
    } else {
      refundMessage = "No refund will be processed due to cancellation timing (<24 hours)."
    }

    // Better confirmation dialog
    const confirmed = window.confirm(
      `Are you sure you want to cancel this appointment?\n\n` +
      `Service: ${appointment.service_name}\n` +
      `Date: ${appointment.formatted_time}\n\n` +
      `Refund Policy: ${refundMessage}\n\n` +
      `This action cannot be undone.`
    )

    if (!confirmed) return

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

      const data = await response.json()
      setActionLoading(false)
      setActionSuccess('Appointment successfully cancelled!')
      
      // Handle refund information
      if (data.refund_amount > 0) {
        setRefundInfo({
          amount: data.refund_amount,
          reason: data.refund_reason
        })
      } else {
        setRefundInfo({
          amount: 0,
          reason: data.refund_reason || 'no_refund'
        })
      }
      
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
    if (!appointment || !token || !newDate || !newHour || !newMinute) return

    setActionLoading(true)
    setActionError('')
    setActionSuccess('')

    try {
      const appointmentDate = new Date(appointment.start_time)
      const newStartTime = new Date(newDate)
      newStartTime.setHours(parseInt(newHour), parseInt(newMinute), 0, 0)
      
      const duration = (new Date(appointment.start_time).getTime() - new Date(appointment.start_time).getTime()) || (60 * 60 * 1000) // Default 1 hour
      const newEndTime = new Date(newStartTime.getTime() + duration)

      const response = await fetch(`/api/booking/confirm/${token}/reschedule`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          new_start_time: newStartTime.toISOString(),
          new_end_time: newEndTime.toISOString()
        })
      })

      if (!response.ok) {
        const errorData = await response.json()
        throw new Error(errorData.detail || 'Failed to reschedule appointment')
      }

      const data = await response.json()
      setActionLoading(false)
      setActionSuccess('Appointment successfully rescheduled!')
      setShowRescheduleForm(false)
      
      // Reload appointment to get new details
      setTimeout(() => {
        window.location.href = data.new_magic_link
      }, 2000)
    } catch (err: any) {
      setActionError(err.message || 'Failed to reschedule appointment')
      setActionLoading(false)
    }
  }

  if (loading) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-slate-50 via-blue-50 to-indigo-50 flex items-center justify-center">
        <div className="text-center">
          <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-indigo-600 mx-auto"></div>
          <p className="mt-4 text-slate-600">Loading appointment details...</p>
        </div>
      </div>
    )
  }

  if (error) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-slate-50 via-blue-50 to-indigo-50 flex items-center justify-center px-4">
        <div className="bg-white/80 backdrop-blur-sm rounded-2xl shadow-xl border border-white/20 p-8 max-w-md w-full">
          <div className="text-center">
            <div className="mx-auto w-16 h-16 bg-red-100 rounded-full flex items-center justify-center mb-4">
              <AlertTriangle className="w-8 h-8 text-red-600" />
            </div>
            <h2 className="text-2xl font-bold text-slate-900 mb-2">Link Error</h2>
            <p className="text-slate-600 mb-6">{error}</p>
            <p className="text-sm text-slate-500">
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
    <div className="min-h-screen bg-gradient-to-br from-slate-50 via-blue-50 to-indigo-50">
      <div className="max-w-2xl mx-auto px-4 py-8 sm:px-6 lg:px-8">
        {/* Header */}
        <div className="text-center mb-8">
          <h1 className="text-3xl font-bold bg-gradient-to-r from-indigo-600 to-purple-600 bg-clip-text text-transparent">
            Appointment Details
          </h1>
          <p className="text-slate-600 mt-2">Manage your booking with ease</p>
        </div>

        {/* Main Card */}
        <div className="bg-white/80 backdrop-blur-sm rounded-2xl shadow-xl border border-white/20 overflow-hidden">
          {/* Content */}
          <div className="p-6 sm:p-8">
            {/* Status Badge */}
            <div className="flex justify-center mb-6">
              <span className={`inline-flex items-center px-4 py-2 rounded-full text-sm font-semibold shadow-sm ${
                isCancelled ? 'bg-red-100 text-red-700' :
                isCompleted ? 'bg-green-100 text-green-700' :
                appointment.status === 'confirmed' ? 'bg-emerald-100 text-emerald-700' :
                appointment.status === 'rescheduled' ? 'bg-blue-100 text-blue-700' :
                'bg-amber-100 text-amber-700'
              }`}>
                {appointment.status.charAt(0).toUpperCase() + appointment.status.slice(1)}
              </span>
            </div>

            {/* Appointment Info */}
            <div className="space-y-4 mb-6">
              <div className="flex items-start gap-4 p-4 bg-gradient-to-r from-slate-50 to-blue-50 rounded-xl">
                <div className="p-3 bg-indigo-100 rounded-lg">
                  <Calendar className="w-5 h-5 text-indigo-600" />
                </div>
                <div className="flex-1">
                  <p className="text-sm font-medium text-slate-500">Service</p>
                  <p className="text-lg font-semibold text-slate-900">{appointment.service_name}</p>
                </div>
              </div>

              <div className="flex items-start gap-4 p-4 bg-gradient-to-r from-slate-50 to-purple-50 rounded-xl">
                <div className="p-3 bg-purple-100 rounded-lg">
                  <Clock className="w-5 h-5 text-purple-600" />
                </div>
                <div className="flex-1">
                  <p className="text-sm font-medium text-slate-500">Date & Time</p>
                  <p className="text-lg font-semibold text-slate-900">{appointment.formatted_time}</p>
                </div>
              </div>

              <div className="flex items-start gap-4 p-4 bg-gradient-to-r from-slate-50 to-emerald-50 rounded-xl">
                <div className="p-3 bg-emerald-100 rounded-lg">
                  <User className="w-5 h-5 text-emerald-600" />
                </div>
                <div className="flex-1">
                  <p className="text-sm font-medium text-slate-500">Stylist</p>
                  <p className="text-lg font-semibold text-slate-900">{appointment.stylist_name}</p>
                  <p className="text-sm text-slate-600">{appointment.stylist_email}</p>
                </div>
              </div>

              <div className="flex items-start gap-4 p-4 bg-gradient-to-r from-slate-50 to-amber-50 rounded-xl">
                <div className="p-3 bg-amber-100 rounded-lg">
                  <div className="w-5 h-5 text-amber-600 font-bold text-sm flex items-center justify-center">
                    {appointment.client_name.charAt(0)}
                  </div>
                </div>
                <div className="flex-1">
                  <p className="text-sm font-medium text-slate-500">Client</p>
                  <p className="text-lg font-semibold text-slate-900">{appointment.client_name}</p>
                </div>
              </div>
            </div>

            {/* Policy Message */}
            {appointment.policy_message && (
              <div className="bg-amber-50 border border-amber-200 rounded-lg p-4 mb-6 flex items-start gap-3">
                <AlertTriangle className="w-5 h-5 text-amber-600 flex-shrink-0 mt-0.5" />
                <div>
                  <p className="text-sm font-medium text-amber-800">Important</p>
                  <p className="text-sm text-amber-700 mt-1">{appointment.policy_message}</p>
                </div>
              </div>
            )}

            {/* Action Error */}
            {actionError && (
              <div className="bg-red-50 border border-red-200 rounded-lg p-4 mb-6 flex items-start gap-3">
                <AlertTriangle className="w-5 h-5 text-red-600 flex-shrink-0 mt-0.5" />
                <div>
                  <p className="text-sm font-medium text-red-800">Error</p>
                  <p className="text-sm text-red-700 mt-1">{actionError}</p>
                </div>
              </div>
            )}

            {/* Action Success */}
            {actionSuccess && (
              <div className="bg-green-50 border border-green-200 rounded-lg p-4 mb-6 flex items-start gap-3">
                <CheckCircle className="w-5 h-5 text-green-600 flex-shrink-0 mt-0.5" />
                <div className="flex-1">
                  <p className="text-sm font-medium text-green-800">Success</p>
                  <p className="text-sm text-green-700 mt-1">{actionSuccess}</p>
                  
                  {/* Refund Information in success message */}
                  {refundInfo && refundInfo.amount > 0 && (
                    <div className="mt-3 bg-white rounded-md p-3 border border-green-200">
                      <p className="text-sm text-green-800">
                        <span className="font-medium">Refund:</span> ${refundInfo.amount.toFixed(2)} 
                        {refundInfo.reason === 'full_refund' && ' (Full refund)'}
                        {refundInfo.reason === 'partial_refund' && ' (Partial refund)'}
                      </p>
                    </div>
                  )}
                  
                  {refundInfo && refundInfo.amount === 0 && (
                    <div className="mt-3 bg-white rounded-md p-3 border border-yellow-200">
                      <p className="text-sm text-yellow-800">
                        <span className="font-medium">No refund:</span> Cancellation timing doesn't qualify for refund
                      </p>
                    </div>
                  )}
                </div>
              </div>
            )}

            {/* Actions */}
            {!isCancelled && !isCompleted && (appointment.can_cancel || appointment.can_reschedule) && (
              <div className="space-y-3">
                {!showRescheduleForm ? (
                  <div className="flex flex-col sm:flex-row gap-3">
                    {appointment.can_reschedule && (
                      <button
                        onClick={() => setShowRescheduleForm(true)}
                        disabled={actionLoading}
                        className="flex-1 bg-gradient-to-r from-indigo-600 to-purple-600 text-white px-6 py-3 rounded-xl font-medium hover:from-indigo-700 hover:to-purple-700 disabled:opacity-50 disabled:cursor-not-allowed transition-all duration-200 flex items-center justify-center gap-2 shadow-lg hover:shadow-xl"
                      >
                        <Calendar className="w-4 h-4" />
                        Reschedule Appointment
                      </button>
                    )}
                    {appointment.can_cancel && (
                      <button
                        onClick={handleCancel}
                        disabled={actionLoading}
                        className="flex-1 bg-gradient-to-r from-red-500 to-pink-500 text-white px-6 py-3 rounded-xl font-medium hover:from-red-600 hover:to-pink-600 disabled:opacity-50 disabled:cursor-not-allowed transition-all duration-200 flex items-center justify-center gap-2 shadow-lg hover:shadow-xl"
                      >
                        <X className="w-4 h-4" />
                        Cancel Appointment
                      </button>
                    )}
                  </div>
                ) : (
                  <button
                    onClick={() => {
                      setShowRescheduleForm(false)
                      setNewDate('')
                      setNewHour('')
                      setNewMinute('')
                      setActionError('')
                    }}
                    disabled={actionLoading}
                    className="w-full bg-slate-200 text-slate-700 px-6 py-3 rounded-xl font-medium hover:bg-slate-300 disabled:opacity-50 disabled:cursor-not-allowed transition-all duration-200 flex items-center justify-center gap-2"
                  >
                    <X className="w-4 h-4" />
                    Cancel Reschedule
                  </button>
                )}
              </div>
            )}

            {/* Reschedule Form */}
            {showRescheduleForm && (
              <form onSubmit={handleReschedule} className="mt-6 bg-gradient-to-br from-indigo-50 to-purple-50 rounded-xl p-6 border border-indigo-100 shadow-sm">
                <div className="flex items-center gap-3 mb-6">
                  <div className="p-2 bg-indigo-100 rounded-lg">
                    <Calendar className="w-5 h-5 text-indigo-600" />
                  </div>
                  <div>
                    <h3 className="text-lg font-semibold text-slate-900">Reschedule Appointment</h3>
                    <p className="text-sm text-slate-600">Choose a new time for your appointment</p>
                  </div>
                </div>
                
                <div className="mb-5">
                  <label htmlFor="newDate" className="block text-sm font-medium text-slate-700 mb-2 flex items-center gap-2">
                    <Calendar className="w-4 h-4 text-slate-500" />
                    Select Date
                  </label>
                  <input
                    type="date"
                    id="newDate"
                    value={newDate}
                    onChange={(e) => setNewDate(e.target.value)}
                    min={format(new Date(), 'yyyy-MM-dd')}
                    required
                    className="w-full px-4 py-3 border border-slate-300 rounded-xl focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 transition-all duration-200"
                  />
                </div>

                <div className="mb-6">
                  <label className="block text-sm font-medium text-slate-700 mb-2 flex items-center gap-2">
                    <Clock className="w-4 h-4 text-slate-500" />
                    Select Time
                  </label>
                  <div className="grid grid-cols-2 gap-3">
                    <div>
                      <select
                        value={newHour}
                        onChange={(e) => setNewHour(e.target.value)}
                        required
                        className="w-full px-4 py-3 border border-slate-300 rounded-xl focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 transition-all duration-200 appearance-none bg-white"
                      >
                        <option value="">Select hour</option>
                        {hours.map(hour => (
                          <option key={hour} value={hour}>
                            {hour > 12 ? hour - 12 : hour} {hour >= 12 ? 'PM' : 'AM'}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div>
                      <select
                        value={newMinute}
                        onChange={(e) => setNewMinute(e.target.value)}
                        required
                        className="w-full px-4 py-3 border border-slate-300 rounded-xl focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 transition-all duration-200 appearance-none bg-white"
                      >
                        <option value="">Select minute</option>
                        {minutes.map(minute => (
                          <option key={minute} value={minute}>
                            {minute}
                          </option>
                        ))}
                      </select>
                    </div>
                  </div>
                  <div className="mt-2 flex items-start gap-2 text-xs text-slate-600 bg-white/50 rounded-lg p-3">
                    <Clock className="w-4 h-4 text-indigo-600 flex-shrink-0 mt-0.5" />
                    <p>
                      <span className="font-medium">Available hours:</span> 9:00 AM - 9:00 PM ({appointment.stylist_timezone || 'local timezone'})<br />
                      <span className="font-medium">Time slots:</span> 15-minute intervals
                    </p>
                  </div>
                </div>

                <div className="flex gap-3">
                  <button
                    type="submit"
                    disabled={actionLoading}
                    className="flex-1 bg-gradient-to-r from-indigo-600 to-purple-600 text-white px-6 py-3 rounded-xl font-medium hover:from-indigo-700 hover:to-purple-700 disabled:opacity-50 disabled:cursor-not-allowed transition-all duration-200 flex items-center justify-center gap-2 shadow-lg hover:shadow-xl"
                  >
                    {actionLoading ? (
                      <>
                        <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" />
                        Rescheduling...
                      </>
                    ) : (
                      <>
                        <ArrowRight className="w-4 h-4" />
                        Confirm Reschedule
                      </>
                    )}
                  </button>
                </div>
              </form>
            )}

            {/* Info for cancelled/completed */}
            {(isCancelled || isCompleted) && (
              <div className="mt-6 bg-slate-50 rounded-xl p-6 text-center">
                <div className={`mx-auto w-12 h-12 rounded-full flex items-center justify-center mb-4 ${
                  isCancelled ? 'bg-red-100' : 'bg-green-100'
                }`}>
                  {isCancelled ? (
                    <X className="w-6 h-6 text-red-600" />
                  ) : (
                    <CheckCircle className="w-6 h-6 text-green-600" />
                  )}
                </div>
                <h3 className="text-lg font-semibold text-slate-900 mb-2">
                  {isCancelled ? 'Appointment Cancelled' : 'Appointment Completed'}
                </h3>
                <p className="text-sm text-slate-600 mb-4">
                  {isCancelled 
                    ? 'This appointment has been cancelled and is no longer scheduled.'
                    : 'This appointment has been completed.'
                  }
                </p>
                
                {/* Refund Information */}
                {isCancelled && refundInfo && refundInfo.amount > 0 && (
                  <div className="bg-green-50 border border-green-200 rounded-lg p-4 mb-4 text-left">
                    <div className="flex items-start gap-3">
                      <CheckCircle className="w-5 h-5 text-green-600 flex-shrink-0 mt-0.5" />
                      <div>
                        <p className="text-sm font-medium text-green-800">Refund Processed</p>
                        <p className="text-sm text-green-700 mt-1">
                          ${refundInfo.amount.toFixed(2)} has been refunded to your original payment method.
                          {refundInfo.reason === 'full_refund' && ' (Full refund)'}
                          {refundInfo.reason === 'partial_refund' && ' (Partial refund)'}
                        </p>
                      </div>
                    </div>
                  </div>
                )}
                
                {isCancelled && refundInfo && refundInfo.amount === 0 && (
                  <div className="bg-yellow-50 border border-yellow-200 rounded-lg p-4 mb-4 text-left">
                    <div className="flex items-start gap-3">
                      <AlertTriangle className="w-5 h-5 text-yellow-600 flex-shrink-0 mt-0.5" />
                      <div>
                        <p className="text-sm font-medium text-yellow-800">No Refund Available</p>
                        <p className="text-sm text-yellow-700 mt-1">
                          According to our cancellation policy, no refund is available for this cancellation due to the timing.
                        </p>
                      </div>
                    </div>
                  </div>
                )}
                
                {appointment.token_expired && (
                  <div className="bg-orange-50 border border-orange-200 rounded-lg p-3 mb-4 text-left">
                    <div className="flex items-start gap-2">
                      <AlertTriangle className="w-4 h-4 text-orange-600 flex-shrink-0 mt-0.5" />
                      <p className="text-sm text-orange-800">
                        <span className="font-medium">Link Expired:</span> This booking link has expired since the appointment was cancelled.
                      </p>
                    </div>
                  </div>
                )}
                <p className="text-sm text-slate-500">
                  If you have any questions, please contact your stylist directly.
                </p>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}