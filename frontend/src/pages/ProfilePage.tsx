import { useState, type FormEvent } from 'react'
import { useMutation } from '@tanstack/react-query'
import { fieldError, toApiError } from '../api/client'
import Button from '../components/Button'
import Card from '../components/Card'
import FormError from '../components/FormError'
import SelectField from '../components/SelectField'
import TextField from '../components/TextField'
import { useAuth } from '../context/auth-context'
import { zones } from '../lib/timezones'

export default function ProfilePage() {
  const { user, updateProfile } = useAuth()
  const [displayName, setDisplayName] = useState(user?.display_name ?? '')
  const [timezone, setTimezone] = useState(user?.timezone ?? 'UTC')
  const save = useMutation({ mutationFn: () => updateProfile({ display_name: displayName, timezone }) })

  if (!user) return null // RequireAuth makes this impossible; it keeps the types honest

  const error = save.error ? toApiError(save.error) : null
  const changed = displayName !== user.display_name || timezone !== user.timezone
  // Keep a stored timezone that the browser's list does not know, so nothing is silently changed.
  const options = Array.from(new Set([user.timezone, ...zones])).map((zone) => ({ value: zone, label: zone }))
  const initial = (user.display_name || user.email).charAt(0).toUpperCase()

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    save.mutate()
  }

  return (
    <div className="space-y-4">
      <header>
        <p className="text-sm text-muted">Just for you</p>
        <h1 className="font-display text-3xl font-bold">Profile</h1>
      </header>

      <Card>
        <div className="flex items-center gap-3">
          <span
            aria-hidden="true"
            className="flex h-12 w-12 flex-none items-center justify-center rounded-full bg-accent text-lg font-semibold text-on-accent"
          >
            {initial}
          </span>
          <div className="min-w-0">
            <p className="truncate font-semibold">{user.display_name || user.email}</p>
            <p className="truncate text-sm text-muted">{user.email}</p>
          </div>
        </div>
        <p className="mt-2 text-xs text-muted">Your email is how you log in. It can't be changed here.</p>
      </Card>

      <Card>
        <form onSubmit={handleSubmit} className="space-y-3">
          <FormError error={error} />
          <TextField
            label="Display name"
            autoComplete="name"
            value={displayName}
            onChange={setDisplayName}
            error={fieldError(error, 'display_name')}
          />
          <SelectField label="Timezone" value={timezone} onChange={setTimezone} options={options} />
          {fieldError(error, 'timezone') && (
            <p role="alert" className="text-sm text-missed-ink">
              {fieldError(error, 'timezone')}
            </p>
          )}
          <p className="text-xs text-muted">Reminders and times are shown in this timezone.</p>
          <Button type="submit" className="w-full" disabled={!changed || save.isPending}>
            Save changes
          </Button>
          {save.isSuccess && !changed && (
            <p role="status" className="text-sm text-taken-ink">
              Saved.
            </p>
          )}
        </form>
      </Card>
    </div>
  )
}