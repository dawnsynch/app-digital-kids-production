type LoadingIndicatorProps = {
  label: string
  compact?: boolean
  className?: string
}

export default function LoadingIndicator({ label, compact = false, className = '' }: LoadingIndicatorProps) {
  if (compact) {
    return <span className={`loading-indicator loading-indicator--compact ${className}`.trim()} aria-hidden="true" />
  }

  return <div className={`loading-indicator__status ${className}`.trim()} role="status" aria-live="polite">
    <span className="loading-indicator" aria-hidden="true" />
    <span>{label}</span>
  </div>
}
