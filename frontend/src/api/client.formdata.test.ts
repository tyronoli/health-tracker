import { afterEach, describe, expect, it, vi } from 'vitest'
import { api } from './client'

afterEach(() => {
  vi.unstubAllGlobals()
  document.cookie = 'csrftoken=; Max-Age=0; path=/'
})

describe('api client with FormData', () => {
  it('sends the form as it is and lets the browser set the content type', async () => {
    document.cookie = 'csrftoken=abc123; path=/'
    const fetchMock = vi.fn().mockResolvedValue(new Response('{}', { status: 201 }))
    vi.stubGlobal('fetch', fetchMock)
    const form = new FormData()
    form.append('kind', 'medicine_image')

    await api('/api/uploads/', { method: 'POST', body: form })

    const [, init] = fetchMock.mock.calls[0]
    expect(init.body).toBe(form)
    expect(init.headers['Content-Type']).toBeUndefined() // the browser adds the boundary
    expect(init.headers['X-CSRFToken']).toBe('abc123')
  })
})