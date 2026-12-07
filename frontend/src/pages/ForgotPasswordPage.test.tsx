import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { jsonResponse, mockApi } from '../test/mockApi'
import ForgotPasswordPage from './ForgotPasswordPage'

const REQUEST = 'POST /api/auth/password/reset/'

function renderForgot() {
  return render(
    <MemoryRouter>
      <ForgotPasswordPage />
    </MemoryRouter>,
  )
}

beforeEach(() => {
  document.cookie = 'csrftoken=test-token; path=/'
})

afterEach(() => {
  vi.unstubAllGlobals()
  document.cookie = 'csrftoken=; Max-Age=0; path=/'
})

describe('forgot password', () => {
  it('sends the email and shows the same neutral message', async () => {
    let sent: unknown
    mockApi({
      [REQUEST]: (init) => {
        sent = JSON.parse(String(init?.body))
        return jsonResponse(204)
      },
    })
    renderForgot()

    await userEvent.setup().type(await screen.findByLabelText(/email/i), 'alex@example.com')
    await userEvent.setup().click(screen.getByRole('button', { name: 'Send reset link' }))

    expect(await screen.findByText(/if an account exists for that email/i)).toBeInTheDocument()
    expect(sent).toEqual({ email: 'alex@example.com' })
  })

  it('shows how long to wait when rate limited', async () => {
    mockApi({
      [REQUEST]: () =>
        jsonResponse(429, {
          error: { code: 'rate_limited', message: 'Too many requests. Please wait 42 seconds and try again.' },
        }),
    })
    renderForgot()
    const user = userEvent.setup()

    await user.type(await screen.findByLabelText(/email/i), 'alex@example.com')
    await user.click(screen.getByRole('button', { name: 'Send reset link' }))

    expect(await screen.findByText(/wait 42 seconds/i)).toBeInTheDocument()
    expect(screen.queryByText(/if an account exists/i)).not.toBeInTheDocument()
  })

  it('shows a problem with the email under the field', async () => {
    mockApi({
      [REQUEST]: () =>
        jsonResponse(400, {
          error: {
            code: 'validation_error',
            message: 'One or more fields are invalid.',
            fields: { email: ['Enter a valid email address.'] },
          },
        }),
    })
    renderForgot()
    const user = userEvent.setup()

    await user.type(await screen.findByLabelText(/email/i), 'a@b.co')
    await user.click(screen.getByRole('button', { name: 'Send reset link' }))

    expect(await screen.findByText('Enter a valid email address.')).toBeInTheDocument()
  })

  it('links back to the login page', async () => {
    renderForgot()
    expect(await screen.findByRole('link', { name: /back to log in/i })).toHaveAttribute('href', '/login')
  })
})