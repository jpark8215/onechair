interface SetupCardProps {
  title: string
  done: boolean
  optional?: boolean
}

export default function SetupCard({ title, done, optional }: SetupCardProps) {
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
