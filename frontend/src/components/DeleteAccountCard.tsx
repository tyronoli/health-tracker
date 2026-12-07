import { useState, type FormEvent } from 'react'
import { useMutation } from '@tanstack/react-query'
import { deleteAccount } from '../api/auth'
import { fieldError, toApiError } from '../api/client'
import { useAuth } from '../context/auth-context'
import Button from './Button'
import Card from './Card'
import FormError from './FormError'
import TextField from './TextField'

export default function DeleteAccountCard() {
  const { logout } = useAuth()
  const [confirming, setConfirming] = useState(false)
  const [password, setPassword] = useState('')
  const remove = useMutation({
    mutationFn: () => deleteAccount(password),
    // The account is gone, so the server will answer 401 to the logout call. That is fine:
    // logout() ignores it and clears this browser's cached data and screens.
    onSuccess: () => logout(),
  })
  const error = remove.error ? toApiError(remove.error) : null

  function cancel() {
    setConfirming(false)
    setPassword('')
    remove.reset()
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    remove.mutate()
  }

  return (
    <Card>
      <h2 className="font-display text-xl font-bold">Delete my account</h2>
      {confirming ? (
        <form onSubmit={handleSubmit} className="mt-3 space-y-3">
          <p className="text-sm">
            This deletes your account and all your medications, doses, appointments and settings.
            It cannot be undone. People you share with lose access. Download your data first if
            you want a copy.
          </p>
          <FormError error={error} />
          <TextField
            label="Confirm with your password"
            type="password"
            autoComplete="current-password"
            required
            value={password}
            onChange={setPassword}
            error={fieldError(error, 'password')}
          />
          <div className="flex gap-2">
            <Button type="submit" variant="danger" disabled={remove.isPending}>
              Yes, delete everything
            </Button>
            <Button variant="secondary" onClick={cancel}>
              Cancel
            </Button>
          </div>
        </form>
      ) : (
        <>
          <p className="mt-1 text-sm text-muted">Permanently remove your account and its data.</p>
          <Button variant="danger" className="mt-3 w-full" onClick={() => setConfirming(true)}>
            Delete my account
          </Button>
        </>
      )}
    </Card>
  )
}