import { useState, type FormEvent } from 'react'
import { Link } from 'react-router'
import { requestPasswordReset } from '../api/auth'
import { fieldError, toApiError, type ApiError } from '../api/client'
import AuthCard from '../components/AuthCard'
import Button from '../components/Button'
import FormError from '../components/FormError'
import TextField from '../components/TextField'

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState('')
  const [error, setError] = useState<ApiError | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [sent, setSent] = useState(false)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSubmitting(true)
    setError(null)
    try {
      await requestPasswordReset(email)
      setSent(true) // the same message for every email: the server never says if the account exists
    } catch (err) {
      setError(toApiError(err))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <AuthCard title="Forgot your password?">
      {sent ? (
        <p role="status" className="text-sm">
          If an account exists for that email, we sent a link to choose a new password. It works for 1
          hour. Check your spam folder if you don't see it.
        </p>
      ) : (
        <form onSubmit={handleSubmit} className="space-y-4">
          <p className="text-sm text-muted">Enter your email and we will send you a link.</p>
          <FormError error={error} />
          <TextField
            label="Email"
            type="email"
            autoComplete="username"
            required
            value={email}
            onChange={setEmail}
            error={fieldError(error, 'email')}
          />
          <Button type="submit" disabled={submitting} className="w-full">
            Send reset link
          </Button>
        </form>
      )}
      <p className="mt-4 text-sm">
        <Link to="/login" className="font-medium text-accent-ink underline">
          Back to log in
        </Link>
      </p>
    </AuthCard>
  )
}