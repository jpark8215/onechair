import { useEffect, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { apiPost } from '../../hooks/useApi'

export default function StripeCallback() {
  const [searchParams] = useSearchParams()
  const navigate = useNavigate()
  const [error, setError] = useState('')

  useEffect(() => {
    const code = searchParams.get('code')
    if (!code) {
      setError('Missing authorization code')
      return
    }

    apiPost('/api/auth/stripe/callback', { code })
      .then(() => navigate('/dashboard?connected=stripe'))
      .catch((err: Error) => setError(err.message))
  }, [searchParams, navigate])

  return (
    <div className="min-h-screen flex items-center justify-center bg-gray-50">
      <div className="text-center">
        {error ? (
          <>
            <p className="text-red-600 mb-4">{error}</p>
            <button onClick={() => navigate('/dashboard')} className="text-indigo-600">
              Back to dashboard
            </button>
          </>
        ) : (
          <p className="text-gray-600">Connecting Stripe...</p>
        )}
      </div>
    </div>
  )
}
