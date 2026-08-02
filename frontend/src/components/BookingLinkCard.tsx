import { useState } from 'react'

interface BookingLinkCardProps {
  bookingUrl: string | null
}

export default function BookingLinkCard({ bookingUrl }: BookingLinkCardProps) {
  const [copied, setCopied] = useState(false)

  const copyBookingLink = () => {
    if (!bookingUrl) return
    navigator.clipboard.writeText(bookingUrl).then(() => {
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    })
  }

  if (!bookingUrl) return null

  return (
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
  )
}