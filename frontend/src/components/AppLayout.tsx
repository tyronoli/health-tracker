import { Link, Outlet } from 'react-router'
import { ProfileProvider } from '../context/ProfileProvider'
import TabBar from './TabBar'
import MedicalNotice from './MedicalNotice'
import AlertsBell from './AlertsBell'
import { useAuth } from '../context/auth-context'

export default function AppLayout() {
    const { user } = useAuth()
  const initial = (user?.display_name || user?.email || '?').charAt(0).toUpperCase()  
  return (
    <div className="min-h-screen bg-paper text-ink">
      <header className="border-b border-line bg-nav">
        <div className="mx-auto flex max-w-3xl items-center justify-between px-4 py-3">
          <span className="font-display text-lg font-bold">Health Tracker</span>
          <div className="flex items-center gap-2">
            <AlertsBell />
            <Link
              to="/settings"
              aria-label="Settings"
              className="flex h-11 w-11 items-center justify-center rounded-full text-ink hover:bg-accent-soft focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
            >
              <svg
                viewBox="0 0 24 24"
                aria-hidden="true"
                className="h-[22px] w-[22px] fill-none stroke-current stroke-2"
                strokeLinecap="round"
                strokeLinejoin="round"
              >
                <path d="M4 6h9M17 6h3M4 12h3M11 12h9M4 18h11M19 18h1" />
                <circle cx="15" cy="6" r="2" />
                <circle cx="9" cy="12" r="2" />
                <circle cx="17" cy="18" r="2" />
              </svg>
            </Link>
                        <Link
              to="/profile"
              aria-label="Profile"
              className="flex h-11 w-11 items-center justify-center rounded-full bg-accent font-semibold text-on-accent focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
            >
              {initial}
            </Link>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-3xl px-4 pb-28 pt-6">
        <ProfileProvider>
          <Outlet />
        </ProfileProvider>
        <MedicalNotice className="mt-8" />
      </main>
      <TabBar />
    </div>
  )
}