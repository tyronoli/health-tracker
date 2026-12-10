import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ME } from '../test/fixtures'
import { jsonResponse, mockApi } from '../test/mockApi'
import { renderPage } from '../test/render'
import AccountSettingsPage from './AccountSettingsPage'

const { logout } = vi.hoisted(() => ({ logout: vi.fn(async () => {}) }))
vi.mock('../context/auth-context', () => ({ useAuth: () => ({ logout }) }))

const PROFILES = 'GET /api/profiles/'
const profiles = () => jsonResponse(200, [ME])

function renderAccount() {
  return renderPage(<AccountSettingsPage />, { route: '/settings/account', path: '/settings/account' })
}

beforeEach(() => {
  logout.mockClear()
  document.cookie = 'csrftoken=test-token; path=/'
})

afterEach(() => {
  vi.unstubAllGlobals()
  document.cookie = 'csrftoken=; Max-Age=0; path=/'
})

describe('account page', () => {
  it('has a title and a way back to the settings menu', async () => {
    mockApi({ [PROFILES]: profiles })
    renderAccount()
    expect(await screen.findByRole('heading', { name: 'Account' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Back' })).toHaveAttribute('href', '/settings')
  })

  it('logs out', async () => {
    mockApi({ [PROFILES]: profiles })
    renderAccount()

    await userEvent.setup().click(await screen.findByRole('button', { name: 'Log out' }))

    expect(logout).toHaveBeenCalledTimes(1)
  })
})

describe('change password', () => {
  const CHANGE = 'POST /api/auth/password/change/'

  async function fill(user: ReturnType<typeof userEvent.setup>, oldPw: string, newPw: string) {
    await user.type(await screen.findByLabelText('Current password'), oldPw)
    await user.type(screen.getByLabelText('New password'), newPw)
    await user.click(screen.getByRole('button', { name: 'Change password' }))
  }

  it('changes the password, confirms it and clears the fields', async () => {
    let sent: unknown
    mockApi({
      [PROFILES]: profiles,
      [CHANGE]: (init) => {
        sent = JSON.parse(String(init?.body))
        return jsonResponse(204)
      },
    })
    renderAccount()

    await fill(userEvent.setup(), 'Old-Passw0rd-fake', 'N3w-Passw0rd-fake')

    expect(await screen.findByText(/password changed/i)).toBeInTheDocument()
    expect(sent).toEqual({ old_password: 'Old-Passw0rd-fake', new_password: 'N3w-Passw0rd-fake' })
    expect(screen.getByLabelText('Current password')).toHaveValue('')
    expect(screen.getByLabelText('New password')).toHaveValue('')
  })

  it('shows a wrong current password under its field', async () => {
    mockApi({
      [PROFILES]: profiles,
      [CHANGE]: () =>
        jsonResponse(400, {
          error: {
            code: 'validation_error',
            message: 'One or more fields are invalid.',
            fields: { old_password: ['Your current password is not correct.'] },
          },
        }),
    })
    renderAccount()

    await fill(userEvent.setup(), 'wrong', 'N3w-Passw0rd-fake')

    expect(await screen.findByText('Your current password is not correct.')).toBeInTheDocument()
    expect(screen.queryByText(/password changed/i)).not.toBeInTheDocument()
  })

  it('shows a weak new password under its field', async () => {
    mockApi({
      [PROFILES]: profiles,
      [CHANGE]: () =>
        jsonResponse(400, {
          error: {
            code: 'validation_error',
            message: 'One or more fields are invalid.',
            fields: { new_password: ['This password is too short.'] },
          },
        }),
    })
    renderAccount()

    await fill(userEvent.setup(), 'Old-Passw0rd-fake', 'short')

    expect(await screen.findByText('This password is too short.')).toBeInTheDocument()
  })

  it('shows the rate limit message', async () => {
    mockApi({
      [PROFILES]: profiles,
      [CHANGE]: () =>
        jsonResponse(429, {
          error: { code: 'rate_limited', message: 'Too many requests. Please wait 600 seconds and try again.' },
        }),
    })
    renderAccount()

    await fill(userEvent.setup(), 'x', 'N3w-Passw0rd-fake')

    expect(await screen.findByText(/wait 600 seconds/i)).toBeInTheDocument()
  })
})

describe('delete my account', () => {
  const DELETE = 'DELETE /api/auth/me/'

  it('asks for confirmation before doing anything', async () => {
    mockApi({ [PROFILES]: profiles }) // any other request fails the test
    renderAccount()
    const user = userEvent.setup()

    await user.click(await screen.findByRole('button', { name: 'Delete my account' }))

    expect(screen.getByText(/cannot be undone/i)).toBeInTheDocument()
    expect(screen.getByLabelText('Confirm with your password')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Cancel' }))
    expect(screen.queryByLabelText('Confirm with your password')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Delete my account' })).toBeInTheDocument()
  })

  it('deletes the account with the password, then logs out', async () => {
    let sent: unknown
    mockApi({
      [PROFILES]: profiles,
      [DELETE]: (init) => {
        sent = JSON.parse(String(init?.body))
        return jsonResponse(204)
      },
    })
    renderAccount()
    const user = userEvent.setup()

    await user.click(await screen.findByRole('button', { name: 'Delete my account' }))
    await user.type(screen.getByLabelText('Confirm with your password'), 'Old-Passw0rd-fake')
    await user.click(screen.getByRole('button', { name: 'Yes, delete everything' }))

    await waitFor(() => expect(logout).toHaveBeenCalled())
    expect(sent).toEqual({ password: 'Old-Passw0rd-fake' })
  })

  it('shows a wrong password under the field and does not log out', async () => {
    mockApi({
      [PROFILES]: profiles,
      [DELETE]: () =>
        jsonResponse(400, {
          error: {
            code: 'validation_error',
            message: 'One or more fields are invalid.',
            fields: { password: ['Your password is not correct.'] },
          },
        }),
    })
    renderAccount()
    const user = userEvent.setup()

    await user.click(await screen.findByRole('button', { name: 'Delete my account' }))
    await user.type(screen.getByLabelText('Confirm with your password'), 'wrong')
    await user.click(screen.getByRole('button', { name: 'Yes, delete everything' }))

    expect(await screen.findByText('Your password is not correct.')).toBeInTheDocument()
    expect(logout).not.toHaveBeenCalled()
  })

  it('shows the rate limit message', async () => {
    mockApi({
      [PROFILES]: profiles,
      [DELETE]: () =>
        jsonResponse(429, {
          error: { code: 'rate_limited', message: 'Too many requests. Please wait 900 seconds and try again.' },
        }),
    })
    renderAccount()
    const user = userEvent.setup()

    await user.click(await screen.findByRole('button', { name: 'Delete my account' }))
    await user.type(screen.getByLabelText('Confirm with your password'), 'x')
    await user.click(screen.getByRole('button', { name: 'Yes, delete everything' }))

    expect(await screen.findByText(/wait 900 seconds/i)).toBeInTheDocument()
    expect(logout).not.toHaveBeenCalled()
  })
})