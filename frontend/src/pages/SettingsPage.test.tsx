import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { describe, expect, it } from 'vitest'
import SettingsPage from './SettingsPage'

describe('Settings menu', () => {
  it('lists each section and links to its own page', () => {
    render(
      <MemoryRouter>
        <SettingsPage />
      </MemoryRouter>,
    )
    expect(screen.getByRole('heading', { name: 'Settings' })).toBeInTheDocument()
    const links = screen.getAllByRole('link')
    expect(links.map((l) => l.getAttribute('href'))).toEqual([
      '/profile',
      '/settings/notifications',
      '/settings/appearance',
      '/settings/data',
      '/settings/account',
    ])
    expect(screen.getByRole('link', { name: /^profile/i })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /notifications/i })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /appearance/i })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /^data/i })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /account/i })).toBeInTheDocument()
  })
})