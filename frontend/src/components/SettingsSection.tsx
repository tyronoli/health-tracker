import type { ReactNode } from 'react'
import { Link } from 'react-router'

/** The frame of a settings page: a way back to the menu, a title, then the cards. */
export default function SettingsSection({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="space-y-4">
      <div className="flex items-center gap-3">
        <Link
          to="/settings"
          aria-label="Back"
          className="flex h-11 w-11 items-center justify-center rounded-full border border-line bg-surface text-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
        >
          <svg viewBox="0 0 24 24" className="h-5 w-5 fill-none stroke-current stroke-2" aria-hidden="true">
            <path d="M15 5l-7 7 7 7" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        </Link>
        <div>
          <p className="text-sm text-muted">Settings</p>
          <h1 className="font-display text-2xl font-bold">{title}</h1>
        </div>
      </div>
      {children}
    </div>
  )
}