import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ME, MUM_VIEW, medication, page } from '../test/fixtures'
import { jsonResponse, mockApi } from '../test/mockApi'
import { renderPage } from '../test/render'
import AlertsBell from './AlertsBell'

vi.mock('../context/auth-context', () => ({
  useAuth: () => ({
    user: { id: 1, email: 'alex@example.com', display_name: 'Alex', timezone: 'Asia/Manila' },
  }),
}))

const PROFILES = 'GET /api/profiles/'
const CARE = 'GET /api/care-links/?page_size=100'
const LOW = 'GET /api/refills/low-supply/?profile=1'

const person = (id: number, name: string) => ({ id, display_name: name, email: `${name.toLowerCase()}@example.com` })
const ALEX = person(1, 'Alex')

function link(overrides: Record<string, unknown>) {
  return {
    id: 10,
    caregiver: person(3, 'Sam'),
    recipient: ALEX,
    permission: 'view',
    status: 'pending',
    created_at: '2026-11-20T01:00:00Z',
    responded_at: null,
    ...overrides,
  }
}

const SAM_REQUEST = link({ id: 10 })
const KIM_REQUEST = link({ id: 11, caregiver: person(4, 'Kim'), permission: 'edit' })
const DAD_VIEWER = link({ id: 12, caregiver: person(5, 'Dad'), status: 'active' })
const GRAN_WAITING = link({ id: 14, caregiver: ALEX, recipient: person(6, 'Gran'), status: 'pending' })

const STATIN = medication({ id: 8, name: 'Atorvastatin', pills_remaining: 6, low_supply: true })

const profiles = () => jsonResponse(200, [ME])

function renderBell() {
  return renderPage(<AlertsBell />, { route: '/', path: '/' })
}

beforeEach(() => {
  document.cookie = 'csrftoken=test-token; path=/'
})

afterEach(() => {
  vi.unstubAllGlobals()
  document.cookie = 'csrftoken=; Max-Age=0; path=/'
})

describe('alerts bell', () => {
  it('says so when nothing needs attention', async () => {
    mockApi({
      [PROFILES]: profiles,
      [CARE]: () => jsonResponse(200, page([])),
      [LOW]: () => jsonResponse(200, []),
    })
    renderBell()

    await userEvent.setup().click(await screen.findByRole('button', { name: 'Alerts' }))

    expect(await screen.findByText(/nothing needs your attention/i)).toBeInTheDocument()
  })

  it('counts requests for me plus low-supply medications, and nothing else', async () => {
    mockApi({
      [PROFILES]: profiles,
      // Sam and Kim ask to see my data. Dad already has access. Gran has not answered MY request.
      [CARE]: () => jsonResponse(200, page([SAM_REQUEST, KIM_REQUEST, DAD_VIEWER, GRAN_WAITING])),
      [LOW]: () => jsonResponse(200, [STATIN]),
    })
    renderBell()

    expect(await screen.findByRole('button', { name: 'Alerts, 3' })).toBeInTheDocument()
  })

  it('lists each item with a link to the screen that deals with it', async () => {
    mockApi({
      [PROFILES]: profiles,
      [CARE]: () => jsonResponse(200, page([SAM_REQUEST])),
      [LOW]: () => jsonResponse(200, [STATIN]),
    })
    renderBell()

    await userEvent.setup().click(await screen.findByRole('button', { name: 'Alerts, 2' }))

    expect(screen.getByRole('link', { name: /Sam wants to see your data/ })).toHaveAttribute('href', '/care')
    expect(screen.getByRole('link', { name: /Atorvastatin is running low/ })).toHaveAttribute(
      'href',
      '/medications/8',
    )
    expect(screen.getByText('6 pills left')).toBeInTheDocument()
  })

  it("only asks about my own data, even when I am viewing someone else's profile", async () => {
    localStorage.setItem('ht-profile', '2')
    const fetchMock = mockApi({
      [PROFILES]: () => jsonResponse(200, [ME, MUM_VIEW]),
      [CARE]: () => jsonResponse(200, page([])),
      [LOW]: () => jsonResponse(200, [STATIN]),
    })
    renderBell()

    expect(await screen.findByRole('button', { name: 'Alerts, 1' })).toBeInTheDocument()
    const urls = fetchMock.mock.calls.map((call) => String(call[0]))
    expect(urls).toContain('/api/refills/low-supply/?profile=1')
    expect(urls.some((url) => url.includes('profile=2'))).toBe(false)
  })

  it('closes with Escape', async () => {
    mockApi({
      [PROFILES]: profiles,
      [CARE]: () => jsonResponse(200, page([])),
      [LOW]: () => jsonResponse(200, []),
    })
    renderBell()
    const user = userEvent.setup()

    const bell = await screen.findByRole('button', { name: 'Alerts' })
    await user.click(bell)
    expect(bell).toHaveAttribute('aria-expanded', 'true')

    await user.keyboard('{Escape}')
    expect(bell).toHaveAttribute('aria-expanded', 'false')
  })

  it('goes to the item and closes the list when an item is followed', async () => {
    mockApi({
      [PROFILES]: profiles,
      [CARE]: () => jsonResponse(200, page([SAM_REQUEST])),
      [LOW]: () => jsonResponse(200, []),
    })
    renderBell()
    const user = userEvent.setup()

    await user.click(await screen.findByRole('button', { name: 'Alerts, 1' }))
    await user.click(screen.getByRole('link', { name: /Sam wants to see your data/ }))

    expect(await screen.findByTestId('location')).toHaveTextContent('/care')
  })

  it('still counts what it could load when one list fails, and says so', async () => {
    mockApi({
      [PROFILES]: profiles,
      [CARE]: () => jsonResponse(200, page([SAM_REQUEST])),
      [LOW]: () => jsonResponse(500, { error: { code: 'server_error', message: 'Boom' } }),
    })
    renderBell()

    await userEvent.setup().click(await screen.findByRole('button', { name: 'Alerts, 1' }))

    expect(screen.getByText(/some alerts could not be loaded/i)).toBeInTheDocument()
  })
})