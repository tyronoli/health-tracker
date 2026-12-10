import { Link } from 'react-router'
import Card from '../components/Card'

// Measurements and Lab results are added here by V1.1-4 and V1.1-6.
const ITEMS = [
  { to: '/medications', title: 'Medications', hint: 'Doses, schedules and refills' },
  { to: '/appointments', title: 'Appointments', hint: 'Upcoming visits and the calendar' },
]

export default function HealthPage() {
  return (
    <div className="space-y-4">
      <header>
        <p className="text-sm text-muted">Everything you keep track of</p>
        <h1 className="font-display text-3xl font-bold">Health</h1>
      </header>
      <ul className="space-y-3">
        {ITEMS.map((item) => (
          <li key={item.to}>
            <Card>
              <Link
                to={item.to}
                className="flex min-h-11 items-center justify-between gap-3 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
              >
                <span>
                  <span className="block font-semibold text-accent-ink">{item.title}</span>
                  <span className="block text-sm text-muted">{item.hint}</span>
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