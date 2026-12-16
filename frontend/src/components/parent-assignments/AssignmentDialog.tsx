import { useEffect, useRef, type ReactNode } from 'react'

type Props = {
  open: boolean
  title: string
  children: ReactNode
  confirmLabel: string
  pendingLabel?: string
  pending?: boolean
  onConfirm: () => void
  onClose: () => void
}

export default function AssignmentDialog({ open, title, children, confirmLabel, pendingLabel, pending, onConfirm, onClose }: Props) {
  const cancelRef = useRef<HTMLButtonElement>(null)
  const closeRef = useRef(onClose)
  const pendingRef = useRef(pending)
  closeRef.current = onClose
  pendingRef.current = pending
  useEffect(() => {
    if (!open) return
    const previousFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === 'Escape' && !pendingRef.current) closeRef.current()
    }
    document.addEventListener('keydown', closeOnEscape)
    cancelRef.current?.focus()
    return () => {
      document.removeEventListener('keydown', closeOnEscape)
      previousFocus?.focus()
    }
  }, [open])
  if (!open) return null
  return <div className="assignment-dialog__backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget && !pending) onClose() }}>
    <section className="assignment-dialog" role="dialog" aria-modal="true" aria-labelledby="assignment-dialog-title">
      <button type="button" className="assignment-dialog__close" aria-label="Close dialog" disabled={pending} onClick={onClose}>×</button>
      <h2 id="assignment-dialog-title">{title}</h2>
      <div className="assignment-dialog__body">{children}</div>
      <div className="assignment-dialog__actions">
        <button ref={cancelRef} type="button" disabled={pending} onClick={onClose}>Keep Assignment</button>
        <button type="button" className="assignment-button assignment-button--primary" disabled={pending} onClick={onConfirm}>{pending ? pendingLabel || 'Working…' : confirmLabel}</button>
      </div>
    </section>
  </div>
}
