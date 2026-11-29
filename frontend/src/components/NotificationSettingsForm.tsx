import { toApiError } from '../api/client'
import type { NotificationSettings } from '../api/types'
import { useNotificationSettings, useUpdateNotificationSettings } from '../hooks/useNotificationSettings'
import { GRACE_OPTIONS, LEAD_OPTIONS, withCurrent } from '../lib/notifications'
import Card from './Card'
import QueryError from './QueryError'
import SelectField from './SelectField'
import ToggleField from './ToggleField'

const toSelect = (options: { value: number; label: string }[]) =>
  options.map((option) => ({ value: String(option.value), label: option.label }))

export default function NotificationSettingsForm() {
  const query = useNotificationSettings()
  const update = useUpdateNotificationSettings()

  if (query.isPending) return <p className="text-muted">Loading settings…</p>
  if (query.isError) {
    return <QueryError message="We couldn't load your settings." onRetry={() => void query.refetch()} />
  }

  const s = query.data
  const save = (changes: Partial<NotificationSettings>) => update.mutate(changes)
  const error = update.error ? toApiError(update.error) : null
  const problem = error ? Object.values(error.fields).flat().join(' ') || error.message : null

  return (
    <Card className="space-y-3">
      <h2 className="font-display text-xl font-bold">Reminders</h2>
      <ToggleField
        label="Email reminders"
        hint="Doses, appointments and low supply, by email."
        checked={s.email_enabled}
        disabled={update.isPending}
        onChange={(checked) => save({ email_enabled: checked })}
      />
      <ToggleField
        label="Push reminders"
        hint="Sent to every device where you turned notifications on."
        checked={s.push_enabled}
        disabled={update.isPending}
        onChange={(checked) => save({ push_enabled: checked })}
      />
      <SelectField
        label="Remind me about appointments"
        value={String(s.appointment_reminder_minutes)}
        onChange={(value) => save({ appointment_reminder_minutes: Number(value) })}
        options={toSelect(
          withCurrent(LEAD_OPTIONS, s.appointment_reminder_minutes, (n) => `${n} minutes before`),
        )}
      />
      <SelectField
        label="Mark a dose as missed after"
        value={String(s.missed_dose_grace_minutes)}
        onChange={(value) => save({ missed_dose_grace_minutes: Number(value) })}
        options={toSelect(withCurrent(GRACE_OPTIONS, s.missed_dose_grace_minutes, (n) => `${n} minutes`))}
      />
      {problem && (
        <p role="alert" className="rounded-xl bg-missed-bg px-3 py-2 text-sm text-missed-ink">
          {problem}
        </p>
      )}
      {update.isSuccess && (
        <p role="status" className="text-sm text-taken-ink">
          Saved.
        </p>
      )}
    </Card>
  )
}