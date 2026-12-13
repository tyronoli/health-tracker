import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { useQuery } from '@tanstack/react-query'
import { getToday } from '../api/doses'
import ProfileNote from '../components/ProfileNote'
import ProfileSwitcher from '../components/ProfileSwitcher'
import StatusTag from '../components/StatusTag'
import { useProfiles } from '../context/profile-context'
import { useAppointments } from '../hooks/useAppointments'
import { useMedications } from '../hooks/useMedications'
import { formatWhen } from '../lib/appointments'

type Tone = 'accent' | 'info'
const TONES: Record<Tone, string> = { accent: 'bg-accent-soft text-accent-ink', info: 'bg-info-bg text-info-ink' }

function Tile({
  to,
  title,
  tone,
  icon,
  children,
}: {
  to: string
  title: string
  tone: Tone
  icon: ReactNode
  children: ReactNode
}) {
  return (
    <li>
      <Link
        to={to}
        className="flex h-full min-h-44 flex-col gap-3 rounded-2xl border border-line bg-surface p-4 hover:border-accent focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
      >
        <span className="flex items-start justify-between gap-2">
          <span className={`flex h-11 w-11 items-center justify-center rounded-2xl ${TONES[tone]}`}>
            <svg
              viewBox="0 0 24 24"
              aria-hidden="true"
              className="h-6.5 w-6.5 fill-none stroke-current stroke-2"
              strokeLinecap="round"
              strokeLinejoin="round"
            >
              {icon}
            </svg>
          </span>
          <svg
            viewBox="0 0 24 24"
            aria-hidden="true"
            className="mt-0.5 h-4.5 w-4.5 fill-none stroke-muted stroke-2"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <path d="M9 5l7 7-7 7" />
          </svg>
        </span>
        <span className="mt-auto block">
          <span className="block font-display text-lg font-bold">{title}</span>
          {children}
        </span>
      </Link>
    </li>
  )
}

const Line = ({ children }: { children: ReactNode }) => (
  <span className="mt-1 block text-[13px] leading-snug text-muted">{children}</span>
)

function WarningIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true" className="h-3 w-3 fill-none stroke-current stroke-3">
      <path d="M12 3l10 18H2z" strokeLinejoin="round" />
      <path d="M12 10v5M12 18h.01" strokeLinecap="round" />
    </svg>
  )
}

function MedicationsTile({ profileId, canWrite }: { profileId: number; canWrite: boolean }) {
  const meds = useMedications(profileId, true)
  const today = useQuery({ queryKey: ['today', profileId], queryFn: () => getToday(profileId) })

  let body: ReactNode
  if (meds.isError) {
    body = <Line>Couldn't load medications</Line>
  } else if (meds.isPending) {
    body = <Line>Loading…</Line>
  } else if (meds.data.count === 0) {
    body = <Line>{canWrite ? 'Add your first medication' : 'No medications yet'}</Line>
  } else {
    const low = meds.data.results.filter((m) => m.low_supply).length
    const doses = today.data?.doses ?? []
    const taken = doses.filter((d) => d.status === 'taken').length
    body = (
      <>
        {today.isError ? (
          <Line>Couldn't load today's doses</Line>
        ) : today.isPending ? (
          <Line>Loading…</Line>
        ) : doses.length === 0 ? (
          <Line>No doses scheduled today</Line>
        ) : (
          <>
            <Line>{`${taken} of ${doses.length} ${doses.length === 1 ? 'dose' : 'doses'} taken today`}</Line>
            <span aria-hidden="true" className="mt-2 block h-1.5 overflow-hidden rounded-full bg-skipped-bg">
              <span
                className="block h-full rounded-full bg-accent"
                style={{ width: `${Math.round((taken / doses.length) * 100)}%` }}
              />
            </span>
          </>
        )}
        {low > 0 && (
          <span className="mt-2 block">
            <StatusTag status="low">
              <WarningIcon />
              {`${low} low supply`}
            </StatusTag>
          </span>
        )}
      </>
    )
  }

  return (
    <Tile
      to="/medications"
      title="Medications"
      tone="accent"
      icon={
        <>
          <path d="m10.5 20.5 10-10a4.95 4.95 0 1 0-7-7l-10 10a4.95 4.95 0 1 0 7 7Z" />
          <path d="m8.5 8.5 7 7" />
        </>
      }
    >
      {body}
    </Tile>
  )
}

function AppointmentsTile({
  profileId,
  timeZone,
  canWrite,
}: {
  profileId: number
  timeZone: string
  canWrite: boolean
}) {
  const query = useAppointments(profileId, { upcoming: true })
  const next = query.data?.results[0]

  let body: ReactNode
  if (query.isError) {
    body = <Line>Couldn't load appointments</Line>
  } else if (query.isPending) {
    body = <Line>Loading…</Line>
  } else if (!next) {
    body = <Line>{canWrite ? 'No visits yet. Add one' : 'No visits yet'}</Line>
  } else {
    body = (
      <>
        <Line>
          Next: <span className="font-semibold text-ink">{next.title}</span>
        </Line>
        <Line>{formatWhen(next.starts_at, timeZone)}</Line>
      </>
    )
  }

  return (
    <Tile
      to="/appointments"
      title="Appointments"
      tone="info"
      icon={
        <>
          <rect x="3" y="4" width="18" height="17" rx="3" />
          <path d="M8 2v4M16 2v4M3 10h18M9 15l2 2 4-4" />
        </>
      }
    >
      {body}
    </Tile>
  )
}

// Measurements and Lab results get their own boxes when V1.1-4 and V1.1-6 are built.
export default function HealthPage() {
  const { selected, canWrite } = useProfiles()

  return (
    <div className="space-y-4">
      <header>
        <p className="text-sm text-muted">Everything you keep track of</p>
        <h1 className="font-display text-3xl font-bold">Health</h1>
      </header>

      <ProfileSwitcher />
      <ProfileNote noun="health" />

      <ul className="grid grid-cols-2 gap-3">
        <MedicationsTile profileId={selected.user_id} canWrite={canWrite} />
        <AppointmentsTile profileId={selected.user_id} timeZone={selected.timezone} canWrite={canWrite} />
      </ul>
    </div>
  )
}