import { act, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ME } from '../test/fixtures'
import { jsonResponse, mockApi } from '../test/mockApi'
import { renderPage } from '../test/render'
import SettingsPage from './SettingsPage'

const { logout } = vi.hoisted(() => ({ logout: vi.fn(async () => {}) }))
vi.mock('../context/auth-context', () => ({ useAuth: () => ({ logout }) }))

const PROFILES = 'GET /api/profiles/'
const SETTINGS = 'GET /api/notification-settings/'
const DEVICES = 'GET /api/push/subscriptions/'
const profiles = () => jsonResponse(200, [ME])

const DEFAULTS = {
  email_enabled: true,
  push_enabled: true,
  appointment_reminder_minutes: 1440,
  missed_dose_grace_minutes: 60,
}
const settings = (overrides: Record<string, unknown> = {}) => () =>
  jsonResponse(200, { ...DEFAULTS, ...overrides })

const ENDPOINT = 'https://push.example.com/abc'
const DEVICE = { id: 5, endpoint: ENDPOINT, user_agent: 'TestBrowser', created_at: '2026-11-29T01:00:00Z' }

function renderSettings() {
  return renderPage(<SettingsPage />, { route: '/settings', path: '/settings' })
}

/** Pretend this browser supports push. Returns handles so tests can look at what happened. */
function stubBrowserPush({
  permission = 'default',
  subscribed = false,
  answer = 'granted',
}: { permission?: string; subscribed?: boolean; answer?: string } = {}) {
  const state = { subscribed, permission }
  const subscription = {
    endpoint: ENDPOINT,
    toJSON: () => ({ endpoint: ENDPOINT, expirationTime: null, keys: { p256dh: 'P', auth: 'A' } }),
    unsubscribe: vi.fn(async () => {
      state.subscribed = false
      return true
    }),
  }
  const pushManager = {
    getSubscription: vi.fn(async () => (state.subscribed ? subscription : null)),
    subscribe: vi.fn(async () => {
      state.subscribed = true
      return subscription
    }),
  }
  const requestPermission = vi.fn(async () => {
    state.permission = answer
    return answer
  })
  vi.stubGlobal('Notification', {
    get permission() {
      return state.permission
    },
    requestPermission,
  })
  vi.stubGlobal('PushManager', class {})
  Object.defineProperty(navigator, 'serviceWorker', {
    configurable: true,
    value: { ready: Promise.resolve({ pushManager }) },
  })
  return { state, subscription, pushManager, requestPermission }
}

beforeEach(() => {
  logout.mockClear()
  document.cookie = 'csrftoken=test-token; path=/'
})

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
  Reflect.deleteProperty(navigator, 'serviceWorker')
  document.cookie = 'csrftoken=; Max-Age=0; path=/'
})

describe('reminder settings', () => {
  it('shows the current values', async () => {
    mockApi({ [PROFILES]: profiles, [SETTINGS]: settings() })
    renderSettings()

    expect(await screen.findByRole('switch', { name: 'Email reminders' })).toBeChecked()
    expect(screen.getByRole('switch', { name: 'Push reminders' })).toBeChecked()
    expect(screen.getByLabelText('Remind me about appointments')).toHaveValue('1440')
    expect(screen.getByLabelText('Mark a dose as missed after')).toHaveValue('60')
  })

  it('shows a value that is not in the list, so nothing is silently changed', async () => {
    mockApi({
      [PROFILES]: profiles,
      [SETTINGS]: settings({ missed_dose_grace_minutes: 90 }),
    })
    renderSettings()
    expect(await screen.findByLabelText('Mark a dose as missed after')).toHaveValue('90')
    expect(screen.getByRole('option', { name: '90 minutes' })).toBeInTheDocument()
  })

  it('turns email off and saves straight away', async () => {
    let sent: unknown
    mockApi({
      [PROFILES]: profiles,
      [SETTINGS]: settings(),
      'PATCH /api/notification-settings/': (init) => {
        sent = JSON.parse(String(init?.body))
        return jsonResponse(200, { ...DEFAULTS, email_enabled: false })
      },
    })
    renderSettings()

    await userEvent.setup().click(await screen.findByRole('switch', { name: 'Email reminders' }))

    expect(await screen.findByText('Saved.')).toBeInTheDocument()
    expect(sent).toEqual({ email_enabled: false })
    expect(screen.getByRole('switch', { name: 'Email reminders' })).not.toBeChecked()
  })

  it('changes the appointment lead time', async () => {
    let sent: unknown
    mockApi({
      [PROFILES]: profiles,
      [SETTINGS]: settings(),
      'PATCH /api/notification-settings/': (init) => {
        sent = JSON.parse(String(init?.body))
        return jsonResponse(200, { ...DEFAULTS, appointment_reminder_minutes: 60 })
      },
    })
    renderSettings()

    await userEvent
      .setup()
      .selectOptions(await screen.findByLabelText('Remind me about appointments'), '1 hour before')

    await waitFor(() => expect(sent).toEqual({ appointment_reminder_minutes: 60 }))
  })

  it('shows a problem from the server', async () => {
    mockApi({
      [PROFILES]: profiles,
      [SETTINGS]: settings(),
      'PATCH /api/notification-settings/': () =>
        jsonResponse(400, {
          error: {
            code: 'validation_error',
            message: 'One or more fields are invalid.',
            fields: { missed_dose_grace_minutes: ['Ensure this value is greater than or equal to 5.'] },
          },
        }),
    })
    renderSettings()

    await userEvent.setup().selectOptions(await screen.findByLabelText('Mark a dose as missed after'), '15 minutes')

    expect(await screen.findByText(/greater than or equal to 5/i)).toBeInTheDocument()
  })

  it('shows a friendly error and lets you retry', async () => {
    let attempts = 0
    mockApi({
      [PROFILES]: profiles,
      [SETTINGS]: () => {
        attempts += 1
        return attempts === 1
          ? jsonResponse(500, { error: { code: 'server_error', message: 'Boom' } })
          : jsonResponse(200, DEFAULTS)
      },
    })
    renderSettings()
    expect(await screen.findByText(/couldn't load your settings/i)).toBeInTheDocument()
    await userEvent.setup().click(screen.getByRole('button', { name: /try again/i }))
    expect(await screen.findByRole('switch', { name: 'Email reminders' })).toBeInTheDocument()
  })

  it('links to the appearance page', async () => {
    mockApi({ [PROFILES]: profiles, [SETTINGS]: settings() })
    renderSettings()
    expect(await screen.findByRole('link', { name: /appearance/i })).toHaveAttribute('href', '/settings/appearance')
  })
})

describe('push on this device', () => {
  it('says so when the browser cannot do push', async () => {
    mockApi({ [PROFILES]: profiles, [SETTINGS]: settings() })
    renderSettings()
    expect(await screen.findByText(/can't show push notifications/i)).toBeInTheDocument()
  })

  it('explains that an iPhone needs the app installed first', async () => {
    vi.spyOn(navigator, 'userAgent', 'get').mockReturnValue('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X)')
    mockApi({ [PROFILES]: profiles, [SETTINGS]: settings() })
    renderSettings()
    expect(await screen.findByText(/install the app first/i)).toBeInTheDocument()
  })

  it('explains what to do when notifications are blocked', async () => {
    stubBrowserPush({ permission: 'denied' })
    mockApi({ [PROFILES]: profiles, [SETTINGS]: settings(), [DEVICES]: () => jsonResponse(200, []) })
    renderSettings()
    expect(await screen.findByText(/notifications are blocked/i)).toBeInTheDocument()
  })

  it('turns notifications on for this device', async () => {
    const browser = stubBrowserPush()
    let sent: unknown
    mockApi({
      [PROFILES]: profiles,
      [SETTINGS]: settings(),
      [DEVICES]: () => jsonResponse(200, browser.state.subscribed ? [DEVICE] : []),
      'GET /api/push/vapid-public-key/': () => jsonResponse(200, { public_key: 'aGVsbG8' }),
      'POST /api/push/subscriptions/': (init) => {
        sent = JSON.parse(String(init?.body))
        return jsonResponse(201, DEVICE)
      },
    })
    renderSettings()

    await userEvent
      .setup()
      .click(await screen.findByRole('button', { name: 'Turn on notifications on this device' }))

    expect(await screen.findByText('On for this device')).toBeInTheDocument()
    expect(browser.requestPermission).toHaveBeenCalled()
    expect(browser.pushManager.subscribe).toHaveBeenCalledWith(
      expect.objectContaining({ userVisibleOnly: true }),
    )
    expect(sent).toEqual({ endpoint: ENDPOINT, keys: { p256dh: 'P', auth: 'A' } })
  })

    it('stays off and says so when the person dismisses the permission prompt', async () => {
    const browser = stubBrowserPush({ answer: 'default' })
    mockApi({ [PROFILES]: profiles, [SETTINGS]: settings(), [DEVICES]: () => jsonResponse(200, []) })
    renderSettings()

    await userEvent
      .setup()
      .click(await screen.findByRole('button', { name: 'Turn on notifications on this device' }))

    expect(await screen.findByText('Notifications were not allowed on this device.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Turn on notifications on this device' })).toBeInTheDocument()
    expect(browser.pushManager.subscribe).not.toHaveBeenCalled()
  })

  it('shows the blocked instructions when the person blocks notifications', async () => {
    const browser = stubBrowserPush({ answer: 'denied' })
    mockApi({ [PROFILES]: profiles, [SETTINGS]: settings(), [DEVICES]: () => jsonResponse(200, []) })
    renderSettings()

    await userEvent
      .setup()
      .click(await screen.findByRole('button', { name: 'Turn on notifications on this device' }))

    expect(await screen.findByText(/notifications are blocked/i)).toBeInTheDocument()
    expect(browser.pushManager.subscribe).not.toHaveBeenCalled()
  })

  it('turns notifications off for this device', async () => {
    const browser = stubBrowserPush({ subscribed: true, permission: 'granted' })
    let removed = false
    mockApi({
      [PROFILES]: profiles,
      [SETTINGS]: settings(),
      [DEVICES]: () => jsonResponse(200, removed ? [] : [DEVICE]),
      'DELETE /api/push/subscriptions/5/': () => {
        removed = true
        return jsonResponse(204)
      },
    })
    renderSettings()

    await userEvent.setup().click(await screen.findByRole('button', { name: 'Turn off on this device' }))

    expect(await screen.findByRole('button', { name: 'Turn on notifications on this device' })).toBeInTheDocument()
    expect(removed).toBe(true)
    expect(browser.subscription.unsubscribe).toHaveBeenCalled()
  })

  it('sends a test notification', async () => {
    stubBrowserPush({ subscribed: true, permission: 'granted' })
    mockApi({
      [PROFILES]: profiles,
      [SETTINGS]: settings(),
      [DEVICES]: () => jsonResponse(200, [DEVICE]),
      'POST /api/push/test/': () => jsonResponse(200, { sent: 1 }),
    })
    renderSettings()

    await userEvent.setup().click(await screen.findByRole('button', { name: 'Send a test notification' }))

    expect(await screen.findByText('Test sent to 1 device.')).toBeInTheDocument()
  })

  it('shows why a test notification could not be sent', async () => {
    stubBrowserPush({ subscribed: true, permission: 'granted' })
    mockApi({
      [PROFILES]: profiles,
      [SETTINGS]: settings(),
      [DEVICES]: () => jsonResponse(200, [DEVICE]),
      'POST /api/push/test/': () =>
        jsonResponse(409, { error: { code: 'no_subscription', message: 'No device could be reached.' } }),
    })
    renderSettings()

    await userEvent.setup().click(await screen.findByRole('button', { name: 'Send a test notification' }))

    expect(await screen.findByText('No device could be reached.')).toBeInTheDocument()
  })
})

describe('installing the app', () => {
  it('offers the install button when the browser provides one', async () => {
    const prompt = vi.fn().mockResolvedValue(undefined)
    const event = Object.assign(new Event('beforeinstallprompt', { cancelable: true }), {
      prompt,
      userChoice: Promise.resolve({ outcome: 'accepted' }),
    })
    mockApi({ [PROFILES]: profiles, [SETTINGS]: settings() })
    renderSettings()
    await screen.findByRole('heading', { name: 'Settings' })

    await act(async () => {
      window.dispatchEvent(event)
    })
    await userEvent.setup().click(await screen.findByRole('button', { name: 'Install app' }))

    expect(prompt).toHaveBeenCalled()
    await waitFor(() => expect(screen.queryByRole('button', { name: 'Install app' })).not.toBeInTheDocument())
  })

  it('says so when the app is already installed', async () => {
    Object.defineProperty(window, 'matchMedia', {
      writable: true,
      configurable: true,
      value: vi.fn().mockImplementation(() => ({
        matches: true,
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
      })),
    })
    mockApi({ [PROFILES]: profiles, [SETTINGS]: settings() })
    renderSettings()
    expect(await screen.findByText(/already installed/i)).toBeInTheDocument()
  })

    it('shows iPhone instructions', async () => {
    vi.spyOn(navigator, 'userAgent', 'get').mockReturnValue('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X)')
    mockApi({ [PROFILES]: profiles, [SETTINGS]: settings() })
    renderSettings()
    expect(await screen.findByText(/open the Share menu and choose Add to Home Screen/i)).toBeInTheDocument()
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
      [SETTINGS]: settings(),
      [CHANGE]: (init) => {
        sent = JSON.parse(String(init?.body))
        return jsonResponse(204)
      },
    })
    renderSettings()

    await fill(userEvent.setup(), 'Old-Passw0rd-fake', 'N3w-Passw0rd-fake')

    expect(await screen.findByText(/password changed/i)).toBeInTheDocument()
    expect(sent).toEqual({ old_password: 'Old-Passw0rd-fake', new_password: 'N3w-Passw0rd-fake' })
    expect(screen.getByLabelText('Current password')).toHaveValue('')
    expect(screen.getByLabelText('New password')).toHaveValue('')
  })

  it('shows a wrong current password under its field', async () => {
    mockApi({
      [PROFILES]: profiles,
      [SETTINGS]: settings(),
      [CHANGE]: () =>
        jsonResponse(400, {
          error: {
            code: 'validation_error',
            message: 'One or more fields are invalid.',
            fields: { old_password: ['Your current password is not correct.'] },
          },
        }),
    })
    renderSettings()

    await fill(userEvent.setup(), 'wrong', 'N3w-Passw0rd-fake')

    expect(await screen.findByText('Your current password is not correct.')).toBeInTheDocument()
    expect(screen.queryByText(/password changed/i)).not.toBeInTheDocument()
  })

  it('shows a weak new password under its field', async () => {
    mockApi({
      [PROFILES]: profiles,
      [SETTINGS]: settings(),
      [CHANGE]: () =>
        jsonResponse(400, {
          error: {
            code: 'validation_error',
            message: 'One or more fields are invalid.',
            fields: { new_password: ['This password is too short.'] },
          },
        }),
    })
    renderSettings()

    await fill(userEvent.setup(), 'Old-Passw0rd-fake', 'short')

    expect(await screen.findByText('This password is too short.')).toBeInTheDocument()
  })

  it('shows the rate limit message', async () => {
    mockApi({
      [PROFILES]: profiles,
      [SETTINGS]: settings(),
      [CHANGE]: () =>
        jsonResponse(429, {
          error: { code: 'rate_limited', message: 'Too many requests. Please wait 600 seconds and try again.' },
        }),
    })
    renderSettings()

    await fill(userEvent.setup(), 'x', 'N3w-Passw0rd-fake')

    expect(await screen.findByText(/wait 600 seconds/i)).toBeInTheDocument()
  })
})

describe('download my data', () => {
  const EXPORT = 'GET /api/export/'
  const EXCEL = 'GET /api/export/?as=xlsx'

  function stubDownloads() {
    const createUrl = vi.fn(() => 'blob:fake')
    vi.stubGlobal('URL', Object.assign(URL, { createObjectURL: createUrl, revokeObjectURL: vi.fn() }))
    const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
    return { createUrl, click }
  }

  it('downloads the data as a JSON file', async () => {
    const { createUrl, click } = stubDownloads()
    mockApi({
      [PROFILES]: profiles,
      [SETTINGS]: settings(),
      [EXPORT]: () => jsonResponse(200, { exported_at: '2026-12-07T00:00:00Z', medications: [] }),
    })
    renderSettings()

    await userEvent.setup().click(await screen.findByRole('button', { name: 'Download as JSON' }))

    expect(await screen.findByText(/your file was downloaded/i)).toBeInTheDocument()
    expect(createUrl).toHaveBeenCalled()
    expect(click).toHaveBeenCalled()
  })

  it('downloads the data as an Excel file', async () => {
    const { createUrl, click } = stubDownloads()
    mockApi({
      [PROFILES]: profiles,
      [SETTINGS]: settings(),
      [EXCEL]: () => new Response(new Blob(['xlsx-bytes']), { status: 200 }),
    })
    renderSettings()

    await userEvent.setup().click(await screen.findByRole('button', { name: 'Download as Excel' }))

    expect(await screen.findByText(/your file was downloaded/i)).toBeInTheDocument()
    expect(createUrl).toHaveBeenCalled()
    expect(click).toHaveBeenCalled()
  })

  it('shows the rate limit message instead of downloading', async () => {
    const { createUrl } = stubDownloads()
    mockApi({
      [PROFILES]: profiles,
      [SETTINGS]: settings(),
      [EXCEL]: () =>
        jsonResponse(429, {
          error: { code: 'rate_limited', message: 'Too many requests. Please wait 900 seconds and try again.' },
        }),
    })
    renderSettings()

    await userEvent.setup().click(await screen.findByRole('button', { name: 'Download as Excel' }))

    expect(await screen.findByText(/wait 900 seconds/i)).toBeInTheDocument()
    expect(createUrl).not.toHaveBeenCalled()
  })
})

describe('delete my account', () => {
  const DELETE = 'DELETE /api/auth/me/'

  it('asks for confirmation before doing anything', async () => {
    mockApi({ [PROFILES]: profiles, [SETTINGS]: settings() }) // any other request fails the test
    renderSettings()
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
      [SETTINGS]: settings(),
      [DELETE]: (init) => {
        sent = JSON.parse(String(init?.body))
        return jsonResponse(204)
      },
    })
    renderSettings()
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
      [SETTINGS]: settings(),
      [DELETE]: () =>
        jsonResponse(400, {
          error: {
            code: 'validation_error',
            message: 'One or more fields are invalid.',
            fields: { password: ['Your password is not correct.'] },
          },
        }),
    })
    renderSettings()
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
      [SETTINGS]: settings(),
      [DELETE]: () =>
        jsonResponse(429, {
          error: { code: 'rate_limited', message: 'Too many requests. Please wait 900 seconds and try again.' },
        }),
    })
    renderSettings()
    const user = userEvent.setup()

    await user.click(await screen.findByRole('button', { name: 'Delete my account' }))
    await user.type(screen.getByLabelText('Confirm with your password'), 'x')
    await user.click(screen.getByRole('button', { name: 'Yes, delete everything' }))

    expect(await screen.findByText(/wait 900 seconds/i)).toBeInTheDocument()
    expect(logout).not.toHaveBeenCalled()
  })
})