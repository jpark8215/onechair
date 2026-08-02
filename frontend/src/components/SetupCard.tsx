interface SetupCardProps {
  title: string
  done: boolean
  optional?: boolean
  onConnect?: () => void
}

export default function SetupCard({ title, done, optional, onConnect }: SetupCardProps) {
  return (
    <div className={`p-4 rounded-lg border ${done ? 'border-green-200 bg-green-50' : 'border-gray-200 bg-white'}`}>
      <div className="flex items-center justify-between">
        <span className="font-medium text-gray-900 text-sm">{title}</span>
        <div className="flex items-center gap-2">
          {!done && onConnect && (
            <button
              onClick={onConnect}
              className="text-xs px-3 py-1 bg-indigo-600 text-white rounded hover:bg-indigo-700"
            >
              Connect
            </button>
          )}
          <span className={`text-xs ${done ? 'text-green-600' : optional ? 'text-gray-400' : 'text-amber-600'}`}>
            {done ? '✓ Done' : optional ? 'Optional' : 'Required'}
          </span>
        </div>
      </div>
    </div>
  )
}
