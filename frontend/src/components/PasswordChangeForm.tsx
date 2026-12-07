import { useState, type FormEvent } from 'react'
import { useMutation } from '@tanstack/react-query'
import { changePassword } from '../api/auth'
import { fieldError, toApiError } from '../api/client'
import Button from './Button'
import Card from './Card'
import FormError from './FormError'
import TextField from './TextField'

export default function PasswordChangeForm() {
  const [oldPassword, setOldPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const change = useMutation({
    mutationFn: () => changePassword(oldPassword, newPassword),
    onSuccess: () => {
      setOldPassword('')
      setNewPassword('')
    },
  })
  const error = change.error ? toApiError(change.error) : null

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    change.mutate()
  }

  return (
    <Card>
      <h2 className="font-display text-xl font-bold">Change password</h2>
      <p className="mt-1 text-sm text-muted">You stay logged in here. Other devices are logged out.</p>
      <form onSubmit={handleSubmit} className="mt-3 space-y-3">
        <FormError error={error} />
        <TextField
          label="Current password"
          type="password"
          autoComplete="current-password"
          required
          value={oldPassword}
          onChange={setOldPassword}
          error={fieldError(error, 'old_password')}
        />
        <TextField
          label="New password"
          type="password"
          autoComplete="new-password"
          required
          value={newPassword}
          onChange={setNewPassword}
          error={fieldError(error, 'new_password')}
        />
        <Button type="submit" className="w-full" disabled={change.isPending}>
          Change password
        </Button>
        {change.isSuccess && (
          <p role="status" className="text-sm text-taken-ink">
            Password changed.
          </p>
        )}
      </form>
    </Card>
  )
}