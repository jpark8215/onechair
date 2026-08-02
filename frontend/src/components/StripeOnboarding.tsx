import { useState, useEffect } from 'react'
import { apiGet, apiPost } from '../hooks/useApi'

interface StripeOnboardingProps {
  onComplete?: () => void
  onRefresh?: () => void
}

export default function StripeOnboarding({ onComplete, onRefresh }: StripeOnboardingProps) {
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [accountLinkUrl, setAccountLinkUrl] = useState<string | null>(null)
  const [isComplete, setIsComplete] = useState(false)

  useEffect(() => {
    // Check URL parameters for onboarding status
    const urlParams = new URLSearchParams(window.location.search)
    const status = urlParams.get('stripe_onboarding')
    
    if (status === 'complete') {
      verifyOnboardingStatus()
    } else if (status === 'refresh') {
      // User refreshed the onboarding, get a new link
      getAccountLink()
    } else {
      // Initial load, get account link
      getAccountLink()
    }
  }, [])

  const getAccountLink = async () => {
    setLoading(true)
    setError('')
    try {
      const response = await apiGet<{ account_link_url: string; stripe_account_id: string }>('/api/auth/stripe/account-link')
      setAccountLinkUrl(response.account_link_url)
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to initialize Stripe onboarding')
    } finally {
      setLoading(false)
    }
  }

  const verifyOnboardingStatus = async () => {
    setLoading(true)
    setError('')
    try {
      const response = await apiPost<{ onboarding_complete: boolean }>('/api/auth/stripe/verify-onboarding', {})
      if (response.onboarding_complete) {
        setIsComplete(true)
        onComplete?.()
      } else {
        // Onboarding not complete, get new link
        getAccountLink()
      }
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to verify onboarding status')
    } finally {
      setLoading(false)
    }
  }

  const handleStripeConnect = () => {
    if (accountLinkUrl) {
      // Open Stripe onboarding in the same window for embedded experience
      window.location.href = accountLinkUrl
    }
  }

  if (isComplete) {
    return (
      <div className="bg-green-50 border border-green-200 rounded-lg p-6">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 bg-green-500 rounded-full flex items-center justify-center">
            <svg className="w-5 h-5 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
            </svg>
          </div>
          <div>
            <h3 className="font-semibold text-green-900">Stripe connected successfully</h3>
            <p className="text-sm text-green-700">You can now receive deposit payments from customers.</p>
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="bg-white border border-gray-200 rounded-lg p-6">
      <div className="mb-4">
        <h3 className="text-lg font-semibold text-gray-900">Connect Stripe to receive payments</h3>
        <p className="text-sm text-gray-600 mt-1">
          Set up your Stripe account to receive deposit payments. This takes about 2-3 minutes.
        </p>
      </div>

      {error && (
        <div className="mb-4 bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded text-sm">
          {error}
        </div>
      )}

      {loading ? (
        <div className="flex items-center justify-center py-8">
          <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-indigo-600"></div>
        </div>
      ) : accountLinkUrl ? (
        <div className="space-y-4">
          <div className="bg-indigo-50 border border-indigo-200 rounded-lg p-4">
            <h4 className="font-medium text-indigo-900 mb-2">What you'll need:</h4>
            <ul className="text-sm text-indigo-800 space-y-1">
              <li>• Your business information</li>
              <li>• Bank account for payouts</li>
              <li>• Tax ID (SSN for individuals)</li>
            </ul>
          </div>

          <button
            onClick={handleStripeConnect}
            className="w-full flex items-center justify-center gap-2 bg-indigo-600 text-white py-3 px-4 rounded-lg font-medium hover:bg-indigo-700 transition-colors"
          >
            <svg className="w-5 h-5" viewBox="0 0 24 24" fill="currentColor">
              <path d="M13.976 9.15c-2.172-.806-3.356-1.426-3.356-2.409 0-.831.683-1.305 1.901-1.305 2.227 0 4.515.858 6.09 1.631l.89-5.494C18.252.975 15.697 0 12.165 0 9.667 0 7.589.654 6.104 1.872 4.56 3.147 3.757 4.992 3.757 7.218c0 4.039 2.467 5.76 6.476 7.219 2.585.92 3.445 1.574 3.445 2.583 0 .98-.84 1.545-2.354 1.545-1.875 0-4.965-.921-6.99-2.109l-.9 5.555C5.175 22.99 8.385 24 11.714 24c2.641 0 4.843-.624 6.328-1.813 1.664-1.305 2.525-3.236 2.525-5.732 0-4.128-2.524-5.851-6.591-7.305z"/>
            </svg>
            Connect Stripe Account
          </button>

          <p className="text-xs text-gray-500 text-center">
            Powered by Stripe Connect. Your information is secure.
          </p>
        </div>
      ) : (
        <button
          onClick={getAccountLink}
          className="w-full bg-gray-100 text-gray-700 py-3 px-4 rounded-lg font-medium hover:bg-gray-200 transition-colors"
        >
          Try Again
        </button>
      )}
    </div>
  )
}
