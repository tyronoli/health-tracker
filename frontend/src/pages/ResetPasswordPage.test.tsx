import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { jsonResponse, mockApi } from '../test/mockApi'
import Location from '../test/Location'
import ResetPasswordPage from './ResetPasswordPage'

const CONFIRM = 'POST /api/auth/password/reset/confirm/'

function renderReset(route = '/reset-password?uid=MQ&token=abc-123') {
  return render(
    <MemoryRouter initialEntries={[route]}>
      <Routes>
        <Route path="/reset-password" element={<ResetPasswordPage />} />
        <Route path="*" element={<Location />} />
      </Routes>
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

describe('reset password', () => {
  it('sends the link values with the new password, then goes to the login page', async () => {
    let sent: unknown
    mockApi({
      [CONFIRM]: (init) => {
        sent = JSON.parse(String(init?.body))
        return jsonResponse(204)
      },
    })
    renderReset()
    const user = userEvent.setup()

    await user.type(await screen.findByLabelText(/new password/i), 'N3w-Passw0rd-fake')
    await user.click(screen.getByRole('button', { name: 'Set new password' }))

    expect(await screen.findByTestId('location')).toHaveTextContent('/login')
    expect(sent).toEqual({ uid: 'MQ', token: 'abc-123', new_password: 'N3w-Passw0rd-fake' })
  })

  it('shows one message and a way forward when the link is bad or expired', async () => {
    mockApi({
      [CONFIRM]: () =>
        jsonResponse(400, {
          error: {
            code: 'validation_error',
            message: 'One or more fields are invalid.',
            fields: { token: ['This reset link is invalid or has expired. Please ask for a new one.'] },
          },
        }),
    })
    renderReset()
    const user = userEvent.setup()

    await user.type(await screen.findByLabelText(/new password/i), 'N3w-Passw0rd-fake')
    await user.click(screen.getByRole('button', { name: 'Set new password' }))

    expect(await screen.findByText(/invalid or has expired/i)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /ask for a new link/i })).toHaveAttribute('href', '/forgot-password')
    expect(screen.queryByTestId('location')).not.toBeInTheDocument()
  })

  it('shows a weak password problem under the field and keeps the form', async () => {
    mockApi({
      [CONFIRM]: () =>
        jsonResponse(400, {
          error: {
            code: 'validation_error',
            message: 'One or more fields are invalid.',
            fields: { new_password: ['This password is too common.'] },
          },
        }),
    })
    renderReset()
    const user = userEvent.setup()

    await user.type(await screen.findByLabelText(/new password/i), 'password')
    await user.click(screen.getByRole('button', { name: 'Set new password' }))

    expect(await screen.findByText('This password is too common.')).toBeInTheDocument()
    expect(screen.getByLabelText(/new password/i)).toBeInTheDocument()
  })

  it.each(['/reset-password', '/reset-password?uid=MQ', '/reset-password?token=abc'])(
    'does not show a form when the link is incomplete (%s)',
    async (route) => {
      renderReset(route)
      expect(await screen.findByText(/link is not complete/i)).toBeInTheDocument()
      expect(screen.queryByLabelText(/new password/i)).not.toBeInTheDocument()
      expect(screen.getByRole('link', { name: /ask for a new link/i })).toBeInTheDocument()
    },
  )
})