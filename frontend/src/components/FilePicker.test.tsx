import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { jsonResponse, mockApi } from '../test/mockApi'
import FilePicker from './FilePicker'

vi.mock('../lib/image', () => ({ shrinkImage: async (file: File) => file }))

const UPLOAD = {
  id: 3,
  owner: 1,
  kind: 'medicine_image',
  original_name: 'pill.jpg',
  content_type: 'image/jpeg',
  size: 4,
  created_at: '2026-11-22T00:00:00Z',
}

function renderPicker(onUploaded = vi.fn()) {
  const client = new QueryClient({ defaultOptions: { mutations: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <FilePicker kind="medicine_image" profileId={1} onUploaded={onUploaded} />
    </QueryClientProvider>,
  )
  return onUploaded
}

const photo = () => new File(['data'], 'pill.jpg', { type: 'image/jpeg' })

beforeEach(() => {
  document.cookie = 'csrftoken=test-token; path=/'
})

afterEach(() => {
  vi.unstubAllGlobals()
  document.cookie = 'csrftoken=; Max-Age=0; path=/'
})

describe('FilePicker', () => {
  it('uploads the chosen file with its kind and profile', async () => {
    let sent: FormData | undefined
    mockApi({
      'POST /api/uploads/': (init) => {
        sent = init?.body as FormData
        return jsonResponse(201, UPLOAD)
      },
    })
    const onUploaded = renderPicker()

    await userEvent.setup().upload(screen.getByLabelText('Choose a file'), photo())

    await waitFor(() => expect(onUploaded).toHaveBeenCalledWith(UPLOAD))
    expect(sent?.get('kind')).toBe('medicine_image')
    expect(sent?.get('profile')).toBe('1')
    expect((sent?.get('file') as File).name).toBe('pill.jpg')
  })

  it('has a camera input that asks for the back camera', () => {
    renderPicker()
    const camera = screen.getByLabelText('Take a photo')
    expect(camera).toHaveAttribute('capture', 'environment')
    expect(camera).toHaveAttribute('accept', 'image/*')
  })

  it('shows the server message under the picker', async () => {
    mockApi({
      'POST /api/uploads/': () =>
        jsonResponse(400, {
          error: {
            code: 'validation_error',
            message: 'One or more fields are invalid.',
            fields: { file: ['You have reached your storage limit.'] },
          },
        }),
    })
    const onUploaded = renderPicker()

    await userEvent.setup().upload(screen.getByLabelText('Choose a file'), photo())

    expect(await screen.findByText('You have reached your storage limit.')).toBeInTheDocument()
    expect(onUploaded).not.toHaveBeenCalled()
  })

  it('shows a general error when the network fails', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('offline')))
    renderPicker()

    await userEvent.setup().upload(screen.getByLabelText('Choose a file'), photo())

    expect(await screen.findByText(/cannot reach the server/i)).toBeInTheDocument()
  })

  it('shows progress and disables the buttons while uploading', async () => {
    let finish: (r: Response) => void = () => {}
    mockApi({ 'POST /api/uploads/': () => new Promise<Response>((resolve) => (finish = resolve)) as never })
    renderPicker()

    await userEvent.setup().upload(screen.getByLabelText('Choose a file'), photo())

    expect(await screen.findByRole('status')).toHaveTextContent('Uploading')
    expect(screen.getByRole('button', { name: 'Choose file' })).toBeDisabled()
    finish(jsonResponse(201, UPLOAD))
    await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument())
  })
})