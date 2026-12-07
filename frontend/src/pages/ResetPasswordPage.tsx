import { useState, type FormEvent } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router'
import { confirmPasswordReset } from '../api/auth'
import { fieldError, toApiError, type ApiError } from '../api/client'
import AuthCard from '../components/AuthCard'
import Button from '../components/Button'
import FormError from '../components/FormError'
import TextField from '../components/TextField'

const askAgain = (
  <Link to="/forgot-password" className="font-medium text-accent-ink underline">
    Ask for a new link
  </Link>
)

export default function ResetPasswordPage() {
  const [params] = useSearchParams()
  const navigate = useNavigate()
  const uid = params.get('uid')
  const token = params.get('token')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<ApiError | null>(null)
  const [submitting, setSubmitting] = useState(false)

  if (!uid || !token) {
    return (
      <AuthCard title="Reset your password">
        <p className="text-sm">This link is not complete. Open the whole link from the email.</p>
        <p className="mt-4 text-sm">{askAgain}</p>
      </AuthCard>
    )
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSubmitting(true)
    setError(null)
    try {
      await confirmPasswordReset(uid!, token!, password)
      navigate('/login', { replace: true, state: { passwordReset: true } })
    } catch (err) {
      setError(toApiError(err))
      setSubmitting(false)
    }
  }

  const linkProblem = fieldError(error, 'token')

  return (
    <AuthCard title="Choose a new password">
      {linkProblem ? (
        <div role="alert" className="space-y-3 text-sm">
          <p className="rounded-xl bg-missed-bg px-3 py-2 text-missed-ink">{linkProblem}</p>
          <p>{askAgain}</p>
        </div>
      ) : (
        <form onSubmit={handleSubmit} className="space-y-4">
          <FormError error={error} />
          <TextField
            label="New password"
            type="password"
            autoComplete="new-password"
            required
            value={password}
            onChange={setPassword}
            error={fieldError(error, 'new_password')}
          />
          <Button type="submit" disabled={submitting} className="w-full">
            Set new password
          </Button>
        </form>
      )}
    </AuthCard>
  )
}