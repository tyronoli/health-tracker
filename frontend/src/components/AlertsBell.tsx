import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'
import { useAuth } from '../context/auth-context'
import { useAlerts } from '../hooks/useAlerts'
import { pillsText } from '../lib/medication'

const itemClass =
  'block rounded-xl px-3 py-2 hover:bg-accent-soft focus-visible:outline-2 focus-visible:outline-accent'

function Bell({ userId }: { userId: number }) {
  const { requests, lowSupply, count, isPending, hasError } = useAlerts(userId)
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!open) return
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setOpen(false)
    }
    const onPointer = (event: MouseEvent) => {
      if (!box.current?.contains(event.target as Node)) setOpen(false)
    }
    document.addEventListener('keydown', onKey)
    document.addEventListener('mousedown', onPointer)
    return () => {
      document.removeEventListener('keydown', onKey)
      document.removeEventListener('mousedown', onPointer)
    }
  }, [open])

  const close = () => setOpen(false)

  return (
    <div ref={box} className="relative">
      <button
        type="button"
        aria-label={count > 0 ? `Alerts, ${count}` : 'Alerts'}
        aria-expanded={open}
        aria-controls="alerts-panel"
        onClick={() => setOpen((value) => !value)}
        className="relative flex h-11 w-11 items-center justify-center rounded-full text-ink hover:bg-accent-soft focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
      >
        <svg
          viewBox="0 0 24 24"
          aria-hidden="true"
          className="h-[22px] w-[22px] fill-none stroke-current stroke-2"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d="M6 9a6 6 0 0 1 12 0c0 6 2 7 2 7H4s2-1 2-7" />
          <path d="M10 20a2 2 0 0 0 4 0" />
        </svg>
        {count > 0 && (
          <span
            aria-hidden="true"
                        className="absolute right-0.5 top-0.5 flex h-5 min-w-5 items-center justify-center rounded-full bg-alert px-1 text-[11px] font-bold text-on-alert"
          >
            {count > 9 ? '9+' : count}
          </span>
        )}
      </button>

      {open && (
        <div
          id="alerts-panel"
          className="absolute right-0 top-full z-20 mt-2 w-72 rounded-2xl border border-line bg-surface p-2 shadow-lg"
        >
          {isPending && <p className="px-3 py-2 text-sm text-muted">Loading…</p>}
          {!isPending && count === 0 && (
            <p className="px-3 py-2 text-sm text-muted">Nothing needs your attention.</p>
          )}
          {hasError && (
            <p role="alert" className="px-3 py-2 text-sm text-missed-ink">
              Some alerts could not be loaded.
            </p>
          )}
          {count > 0 && (
            <ul>
              {requests.map((link) => (
                <li key={`request-${link.id}`}>
                  <Link to="/care" onClick={close} className={itemClass}>
                    <span className="block text-sm font-semibold">
                      {`${link.caregiver.display_name || link.caregiver.email} wants to see your data`}
                    </span>
                    <span className="block text-xs text-muted">Open the care circle</span>
                  </Link>
                </li>
              ))}
              {lowSupply.map((m) => (
                <li key={`low-${m.id}`}>
                  <Link to={`/medications/${m.id}`} onClick={close} className={itemClass}>
                    <span className="block text-sm font-semibold">{`${m.name} is running low`}</span>
                    <span className="block text-xs text-muted">{`${pillsText(m.pills_remaining)} left`}</span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  )
}

export default function AlertsBell() {
  const { user } = useAuth()
  return user ? <Bell userId={user.id} /> : null
}