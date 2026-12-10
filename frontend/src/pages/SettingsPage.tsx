import { Link } from 'react-router'
import Card from '../components/Card'

const SECTIONS = [
  { to: '/profile', title: 'Profile', hint: 'Your name and timezone' },
  { to: '/settings/notifications', title: 'Notifications', hint: 'Reminders, this device and installing the app' },
  { to: '/settings/appearance', title: 'Appearance', hint: 'Light or dark mode and accent colour' },
  { to: '/settings/data', title: 'Data', hint: 'Download a copy of your data' },
  { to: '/settings/account', title: 'Account', hint: 'Password, log out and delete account' },
]

export default function SettingsPage() {
  return (
    <div className="space-y-4">
      <header>
        <p className="text-sm text-muted">Just for you</p>
        <h1 className="font-display text-3xl font-bold">Settings</h1>
      </header>
      <ul className="space-y-3">
        {SECTIONS.map((section) => (
          <li key={section.to}>
            <Card>
              <Link
                to={section.to}
                className="flex min-h-11 items-center justify-between gap-3 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
              >
                <span>
                  <span className="block font-semibold text-accent-ink">{section.title}</span>
                  <span className="block text-sm text-muted">{section.hint}</span>
                </span>
                <span aria-hidden="true" className="text-accent-ink">›</span>
              </Link>
            </Card>
          </li>
        ))}
      </ul>
    </div>
  )
}