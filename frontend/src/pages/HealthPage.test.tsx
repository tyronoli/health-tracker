import { screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ME, MUM_VIEW, appointment, medication, page } from '../test/fixtures'
import { jsonResponse, mockApi } from '../test/mockApi'
import { renderPage } from '../test/render'
import HealthPage from './HealthPage'

const PROFILES = 'GET /api/profiles/'
const TODAY = (id = 1) => `GET /api/doses/today/?profile=${id}`
const MEDS = (id = 1) => `GET /api/medications/?profile=${id}&active=true&page_size=100`
const APPTS = (id = 1) => `GET /api/appointments/?profile=${id}&upcoming=true&page_size=100`
const profiles = (...list: unknown[]) => () => jsonResponse(200, list)

const dose = (status: string) => ({
  schedule: 1,
  medication: { id: 7, name: 'Metformin', dosage: '500 mg' },
  scheduled_for: '2026-11-22T00:00:00Z',
  status,
  dose_log_id: null,
  logged_at: null,
  pills_per_dose: 1,
})
const today = (doses: unknown[]) => () =>
  jsonResponse(200, { date: '2026-11-22', timezone: 'Asia/Manila', doses })

const FINE = medication({ id: 7, name: 'Metformin' })
const LOW = medication({ id: 8, name: 'Atorvastatin', low_supply: true, pills_remaining: 6 })
const XRAY = appointment() // Thursday 26 Nov, 09:30 in Manila

function renderHealth() {
  return renderPage(<HealthPage />, { route: '/health', path: '/health' })
}

beforeEach(() => {
  document.cookie = 'csrftoken=test-token; path=/'
})

afterEach(() => {
  vi.unstubAllGlobals()
  document.cookie = 'csrftoken=; Max-Age=0; path=/'
})

describe('Health hub: medications box', () => {
  it('shows the doses taken today and how many medications are low', async () => {
    mockApi({
      [PROFILES]: profiles(ME),
      [TODAY()]: today([dose('taken'), dose('taken'), dose('pending'), dose('missed')]),
      [MEDS()]: () => jsonResponse(200, page([FINE, LOW])),
      [APPTS()]: () => jsonResponse(200, page([])),
    })
    renderHealth()

    expect(await screen.findByText('2 of 4 doses taken today')).toBeInTheDocument()
    expect(screen.getByText('1 low supply')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /medications/i })).toHaveAttribute('href', '/medications')
  })

  it('says "dose" for a single dose and shows no low-supply tag when nothing is low', async () => {
    mockApi({
      [PROFILES]: profiles(ME),
      [TODAY()]: today([dose('taken')]),
      [MEDS()]: () => jsonResponse(200, page([FINE])),
      [APPTS()]: () => jsonResponse(200, page([])),
    })
    renderHealth()

    expect(await screen.findByText('1 of 1 dose taken today')).toBeInTheDocument()
    expect(screen.queryByText(/low supply/i)).not.toBeInTheDocument()
  })

  it('says so when there are medications but no doses today', async () => {
    mockApi({
      [PROFILES]: profiles(ME),
      [TODAY()]: today([]),
      [MEDS()]: () => jsonResponse(200, page([FINE])),
      [APPTS()]: () => jsonResponse(200, page([])),
    })
    renderHealth()
    expect(await screen.findByText('No doses scheduled today')).toBeInTheDocument()
  })

  it('invites a first-time user to add a medication', async () => {
    mockApi({
      [PROFILES]: profiles(ME),
      [TODAY()]: today([]),
      [MEDS()]: () => jsonResponse(200, page([])),
      [APPTS()]: () => jsonResponse(200, page([])),
    })
    renderHealth()
    expect(await screen.findByText('Add your first medication')).toBeInTheDocument()
  })
})

describe('Health hub: appointments box', () => {
  it("shows the next appointment in the viewed person's timezone", async () => {
    mockApi({
      [PROFILES]: profiles(ME),
      [TODAY()]: today([]),
      [MEDS()]: () => jsonResponse(200, page([])),
      [APPTS()]: () => jsonResponse(200, page([XRAY, appointment({ id: 6, title: 'Dentist' })])),
    })
    renderHealth()

    expect(await screen.findByText('Chest X-ray')).toBeInTheDocument()
    expect(screen.getByText('Thursday 26 Nov, 09:30')).toBeInTheDocument()
    expect(screen.queryByText('Dentist')).not.toBeInTheDocument() // only the next one
    expect(screen.getByRole('link', { name: /appointments/i })).toHaveAttribute('href', '/appointments')
  })

  it('invites a first-time user to add a visit', async () => {
    mockApi({
      [PROFILES]: profiles(ME),
      [TODAY()]: today([]),
      [MEDS()]: () => jsonResponse(200, page([])),
      [APPTS()]: () => jsonResponse(200, page([])),
    })
    renderHealth()
    expect(await screen.findByText('No visits yet. Add one')).toBeInTheDocument()
  })
})

describe('Health hub: problems and other people', () => {
  it('shows an error in one box without breaking the other', async () => {
    mockApi({
      [PROFILES]: profiles(ME),
      [TODAY()]: today([dose('taken')]),
      [MEDS()]: () => jsonResponse(200, page([FINE])),
      [APPTS()]: () => jsonResponse(500, { error: { code: 'server_error', message: 'Boom' } }),
    })
    renderHealth()

    expect(await screen.findByText("Couldn't load appointments")).toBeInTheDocument()
    expect(screen.getByText('1 of 1 dose taken today')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /appointments/i })).toHaveAttribute('href', '/appointments')
  })

  it('shows a medications error without breaking the appointments box', async () => {
    mockApi({
      [PROFILES]: profiles(ME),
      [TODAY()]: today([]),
      [MEDS()]: () => jsonResponse(500, { error: { code: 'server_error', message: 'Boom' } }),
      [APPTS()]: () => jsonResponse(200, page([XRAY])),
    })
    renderHealth()

    expect(await screen.findByText("Couldn't load medications")).toBeInTheDocument()
    expect(await screen.findByText('Chest X-ray')).toBeInTheDocument()
  })

  it("shows another person's boxes, says whose they are, and has no add wording on view-only", async () => {
    localStorage.setItem('ht-profile', '2')
    mockApi({
      [PROFILES]: profiles(ME, MUM_VIEW),
      [TODAY(2)]: today([]),
      [MEDS(2)]: () => jsonResponse(200, page([])),
      [APPTS(2)]: () => jsonResponse(200, page([])),
    })
    renderHealth()

    expect(await screen.findByText(/viewing Mum's health/i)).toBeInTheDocument()
    expect(screen.getByText('View only')).toBeInTheDocument()
    expect(await screen.findByText('No medications yet')).toBeInTheDocument()
    expect(screen.getByText('No visits yet')).toBeInTheDocument()
    expect(screen.queryByText(/add your first/i)).not.toBeInTheDocument()
  })
})