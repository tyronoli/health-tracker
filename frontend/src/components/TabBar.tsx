import type { ReactNode } from 'react'
import { Link, useLocation } from 'react-router'

const under = (pathname: string, base: string) => pathname === base || pathname.startsWith(`${base}/`)

type Tab = { to: string; label: string; icon: ReactNode; isActive: (pathname: string) => boolean }

const TABS: Tab[] = [
  {
    to: '/',
    label: 'Today',
    isActive: (p) => p === '/',
    icon: (
      <>
        <path d="M3 11l9-8 9 8" />
        <path d="M5 10v10h14V10" />
      </>
    ),
  },
  {
    to: '/health',
    label: 'Health',
    // Medications and appointments live under Health, so the tab stays lit on them.
    isActive: (p) => under(p, '/health') || under(p, '/medications') || under(p, '/appointments'),
    icon: <path d="M12 21s-8-5.2-8-11a4.5 4.5 0 0 1 8-2.8A4.5 4.5 0 0 1 20 10c0 5.8-8 11-8 11Z" />,
  },
  {
    to: '/history',
    label: 'History',
    isActive: (p) => under(p, '/history'),
    icon: (
      <>
        <circle cx="12" cy="12" r="9" />
        <path d="M12 7v5l3 2" />
      </>
    ),
  },
    {
    to: '/care',
    label: 'Care',
    isActive: (p) => under(p, '/care'),
    icon: (
      <>
        <circle cx="9" cy="8" r="3.5" />
        <path d="M2.5 20c0-3.6 2.9-6 6.5-6s6.5 2.4 6.5 6" />
        <circle cx="17.5" cy="9" r="2.5" />
        <path d="M17.5 14.2c2.4 0 4 1.7 4 4.3" />
      </>
    ),
  },
]

export default function TabBar() {
  const { pathname } = useLocation()
  return (
    <nav aria-label="Main" className="fixed inset-x-0 bottom-0 z-10 border-t border-line bg-nav">
      <ul className="mx-auto flex max-w-3xl">
        {TABS.map((tab) => {
          const active = tab.isActive(pathname)
          return (
            <li key={tab.to} className="flex-1">
              <Link
                to={tab.to}
                aria-current={active ? 'page' : undefined}
                className={`flex h-[76px] flex-col items-center justify-center gap-1 text-[11px] focus-visible:outline-2 focus-visible:outline-accent ${
                  active ? 'font-bold text-accent-ink' : 'font-medium text-muted'
                }`}
              >
                <svg
                  viewBox="0 0 24 24"
                  aria-hidden="true"
                  className="h-[22px] w-[22px] fill-none stroke-current stroke-2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                >
                  {tab.icon}
                </svg>
                {tab.label}
              </Link>
            </li>
          )
        })}
      </ul>
    </nav>
  )
}