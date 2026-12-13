import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ME } from '../test/fixtures'
import { jsonResponse, mockApi } from '../test/mockApi'
import { renderPage } from '../test/render'
import DataSettingsPage from './DataSettingsPage'

const PROFILES = 'GET /api/profiles/'
const EXPORT = 'GET /api/export/'
const EXCEL = 'GET /api/export/?as=xlsx'
const profiles = () => jsonResponse(200, [ME])

function renderData() {
  return renderPage(<DataSettingsPage />, { route: '/settings/data', path: '/settings/data' })
}

function stubDownloads() {
  const createUrl = vi.fn(() => 'blob:fake')
  vi.stubGlobal('URL', Object.assign(URL, { createObjectURL: createUrl, revokeObjectURL: vi.fn() }))
  const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
  return { createUrl, click }
}

beforeEach(() => {
  document.cookie = 'csrftoken=test-token; path=/'
})

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
  document.cookie = 'csrftoken=; Max-Age=0; path=/'
})

describe('data page', () => {
  it('has a title and a way back to the settings menu', async () => {
    mockApi({ [PROFILES]: profiles })
    renderData()
    expect(await screen.findByRole('heading', { name: 'Data' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Back' })).toHaveAttribute('href', '/settings')
  })

  it('downloads the data as a JSON file', async () => {
    const { createUrl, click } = stubDownloads()
    mockApi({
      [PROFILES]: profiles,
      [EXPORT]: () => jsonResponse(200, { exported_at: '2026-12-07T00:00:00Z', medications: [] }),
    })
    renderData()

    await userEvent.setup().click(await screen.findByRole('button', { name: 'Download as JSON' }))

    expect(await screen.findByText(/your file was downloaded/i,undefined, { timeout: 3000 })).toBeInTheDocument()
    expect(createUrl).toHaveBeenCalled()
    expect(click).toHaveBeenCalled()
  })

  it('downloads the data as an Excel file', async () => {
    const { createUrl, click } = stubDownloads()
    mockApi({
      [PROFILES]: profiles,
      [EXCEL]: () =>
        new Response(new Uint8Array([0x50, 0x4b, 0x03, 0x04]), {
          status: 200,
          headers: {
            'Content-Type': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
          },
        }),
    })
    renderData()

    await userEvent.setup().click(await screen.findByRole('button', { name: 'Download as Excel' }))

    expect(await screen.findByText(/your file was downloaded/i)).toBeInTheDocument()
    expect(createUrl).toHaveBeenCalled()
    expect(click).toHaveBeenCalled()
  })

  it('shows the rate limit message instead of downloading', async () => {
    const { createUrl } = stubDownloads()
    mockApi({
      [PROFILES]: profiles,
      [EXCEL]: () =>
        jsonResponse(429, {
          error: { code: 'rate_limited', message: 'Too many requests. Please wait 900 seconds and try again.' },
        }),
    })
    renderData()

    await userEvent.setup().click(await screen.findByRole('button', { name: 'Download as Excel' }))

    expect(await screen.findByText(/wait 900 seconds/i)).toBeInTheDocument()
    expect(createUrl).not.toHaveBeenCalled()
  })
})