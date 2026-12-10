import { useState } from 'react'
import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../api/client'
import { ME } from '../test/fixtures'
import { jsonResponse, mockApi } from '../test/mockApi'
import { renderPage } from '../test/render'
import ProfilePage from './ProfilePage'

const INITIAL_USER = { id: 1, email: 'alex@example.com', display_name: 'Alex', timezone: 'Asia/Manila' }

const { updateProfile } = vi.hoisted(() => ({
  updateProfile: vi.fn<(patch: { display_name: string; timezone: string }) => Promise<void>>(async () => {}),
}))

vi.mock('../context/auth-context', () => ({
  useAuth: () => {
    const [user, setUser] = useState(INITIAL_USER)
    return {
      user,
      updateProfile: async (patch: { display_name: string; timezone: string }) => {
        await updateProfile(patch)
        setUser((prev) => ({ ...prev, ...patch }))
      },
    }
  },
}))

const PROFILES = 'GET /api/profiles/'

function renderProfile() {
  return renderPage(<ProfilePage />, { route: '/profile', path: '/profile' })
}

beforeEach(() => {
  updateProfile.mockReset()
  updateProfile.mockResolvedValue(undefined)
  mockApi({ [PROFILES]: () => jsonResponse(200, [ME]) })
})

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('profile page', () => {
  it('shows the current name and timezone, and the email as plain text', async () => {
    renderProfile()

    expect(await screen.findByLabelText('Display name')).toHaveValue('Alex')
    expect(screen.getByLabelText('Timezone')).toHaveValue('Asia/Manila')
    expect(screen.getByText('alex@example.com')).toBeInTheDocument()
    expect(screen.queryByRole('textbox', { name: /email/i })).not.toBeInTheDocument()
  })

  it('keeps Save disabled until something changes', async () => {
    renderProfile()
    const user = userEvent.setup()

    const save = await screen.findByRole('button', { name: 'Save changes' })
    expect(save).toBeDisabled()

    await user.type(screen.getByLabelText('Display name'), 'a')
    expect(save).toBeEnabled()
  })

  it('saves a new name and timezone', async () => {
    renderProfile()
    const user = userEvent.setup()

    const name = await screen.findByLabelText('Display name')
    await user.clear(name)
    await user.type(name, 'Alexandra')
    await user.selectOptions(screen.getByLabelText('Timezone'), 'Europe/London')
    await user.click(screen.getByRole('button', { name: 'Save changes' }))

    expect(await screen.findByText('Saved.')).toBeInTheDocument()
    expect(updateProfile).toHaveBeenCalledWith({ display_name: 'Alexandra', timezone: 'Europe/London' })
  })

  it('shows a timezone problem from the server', async () => {
    updateProfile.mockRejectedValueOnce(
      new ApiError(400, 'validation_error', 'One or more fields are invalid.', {
        timezone: ['Unknown timezone.'],
      }),
    )
    renderProfile()
    const user = userEvent.setup()

    await user.type(await screen.findByLabelText('Display name'), 'x')
    await user.click(screen.getByRole('button', { name: 'Save changes' }))

    expect(await screen.findByText('Unknown timezone.')).toBeInTheDocument()
    expect(screen.queryByText('Saved.')).not.toBeInTheDocument()
  })

  it('shows a general error', async () => {
    updateProfile.mockRejectedValueOnce(new ApiError(500, 'server_error', 'The server had a problem.'))
    renderProfile()
    const user = userEvent.setup()

    await user.type(await screen.findByLabelText('Display name'), 'x')
    await user.click(screen.getByRole('button', { name: 'Save changes' }))

    expect(await screen.findByText('The server had a problem.')).toBeInTheDocument()
  })
})