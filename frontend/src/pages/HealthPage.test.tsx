import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { describe, expect, it } from 'vitest'
import HealthPage from './HealthPage'

describe('Health hub', () => {
  it('links to medications and appointments', () => {
    render(
      <MemoryRouter>
        <HealthPage />
      </MemoryRouter>,
    )
    expect(screen.getByRole('heading', { name: 'Health' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /medications/i })).toHaveAttribute('href', '/medications')
    expect(screen.getByRole('link', { name: /appointments/i })).toHaveAttribute('href', '/appointments')
  })
})