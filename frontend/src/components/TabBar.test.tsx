import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { describe, expect, it } from 'vitest'
import TabBar from './TabBar'

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <TabBar />
    </MemoryRouter>,
  )
}

const currentTab = () => screen.getByRole('link', { current: 'page' })

describe('bottom tabs', () => {
  it('has exactly four tabs that go to the right places', () => {
    renderAt('/')
    const links = screen.getAllByRole('link')
    expect(links.map((l) => l.textContent)).toEqual(['Today', 'Health', 'History', 'Care'])
    expect(links.map((l) => l.getAttribute('href'))).toEqual(['/', '/health', '/history', '/care'])
  })

  it.each([
    ['/', 'Today'],
    ['/health', 'Health'],
    ['/medications', 'Health'],
    ['/medications/new', 'Health'],
    ['/medications/7', 'Health'],
    ['/appointments', 'Health'],
    ['/appointments/5', 'Health'],
    ['/history', 'History'],
    ['/care', 'Care'],
  ])('%s highlights %s, and only that tab', (path, label) => {
    renderAt(path)
    expect(screen.getAllByRole('link', { current: 'page' })).toHaveLength(1)
    expect(currentTab()).toHaveTextContent(label)
  })

  it('highlights no tab on a screen that is not a tab, such as settings', () => {
    renderAt('/settings')
    expect(screen.queryByRole('link', { current: 'page' })).not.toBeInTheDocument()
  })

  it('does not treat a similar path as Health', () => {
    renderAt('/medications-old')
    expect(screen.queryByRole('link', { current: 'page' })).not.toBeInTheDocument()
  })
})