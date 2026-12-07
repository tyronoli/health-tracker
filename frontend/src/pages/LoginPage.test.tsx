import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { AuthProvider } from '../context/AuthProvider'
import { jsonResponse, mockApi } from '../test/mockApi'
import LoginPage from './LoginPage'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'

const NOT_LOGGED_IN = () =>
  jsonResponse(401, { error: { code: 'not_authenticated', message: 'Not logged in.' } })

function renderLogin(state?: unknown) {
  mockApi({ 'GET /api/auth/me/': NOT_LOGGED_IN })
    return render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter initialEntries={[{ pathname: '/login', state }]}>
        <AuthProvider>
          <LoginPage />
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('login page extras', () => {
  it('links to the forgot password page', async () => {
    renderLogin()
    expect(await screen.findByRole('link', { name: /forgot your password/i })).toHaveAttribute(
      'href',
      '/forgot-password',
    )
  })

  it('says the password was changed after a reset', async () => {
    renderLogin({ passwordReset: true })
    expect(await screen.findByText(/password changed/i)).toBeInTheDocument()
  })

  it('shows no such note on a normal visit', async () => {
    renderLogin()
    await screen.findByRole('heading', { name: /log in/i })
    expect(screen.queryByText(/password changed/i)).not.toBeInTheDocument()
  })
})