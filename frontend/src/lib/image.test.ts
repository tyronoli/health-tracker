import { afterEach, describe, expect, it, vi } from 'vitest'
import { MAX_EDGE, shrinkImage, targetSize } from './image'

afterEach(() => {
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

describe('targetSize', () => {
  it.each([
    [4000, 3000, 1600, 1200],
    [3000, 4000, 1200, 1600],
    [1600, 900, 1600, 900],
    [800, 600, 800, 600],
  ])('%i x %i becomes %i x %i', (w, h, expectedW, expectedH) => {
    expect(targetSize(w, h, MAX_EDGE)).toEqual({ width: expectedW, height: expectedH })
  })
})

function fakeImage(name: string, type: string, size: number) {
  return new File([new Uint8Array(size)], name, { type })
}

function stubCanvas(blob: Blob | null) {
  const draw = vi.fn()
  const fill = vi.fn()
  vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue({
    drawImage: draw,
    fillRect: fill,
    fillStyle: '',
  } as unknown as CanvasRenderingContext2D)
  vi.spyOn(HTMLCanvasElement.prototype, 'toBlob').mockImplementation((callback) => callback(blob))
  return { draw, fill }
}

describe('shrinkImage', () => {
  it('leaves a PDF alone', async () => {
    const pdf = fakeImage('r.pdf', 'application/pdf', 5_000_000)
    expect(await shrinkImage(pdf)).toBe(pdf)
  })

  it('leaves a small image alone', async () => {
    vi.stubGlobal('createImageBitmap', vi.fn().mockResolvedValue({ width: 800, height: 600, close: vi.fn() }))
    const small = fakeImage('s.jpg', 'image/jpeg', 100_000)
    expect(await shrinkImage(small)).toBe(small)
  })

  it('scales a big photo down to a JPEG with a .jpg name', async () => {
    const close = vi.fn()
    vi.stubGlobal('createImageBitmap', vi.fn().mockResolvedValue({ width: 4000, height: 3000, close }))
    const { draw, fill } = stubCanvas(new Blob([new Uint8Array(200_000)], { type: 'image/jpeg' }))
    const big = fakeImage('holiday.png', 'image/png', 6_000_000)

    const result = await shrinkImage(big)

    expect(result).not.toBe(big)
    expect(result.name).toBe('holiday.jpg')
    expect(result.type).toBe('image/jpeg')
    expect(result.size).toBe(200_000)
    expect(fill).toHaveBeenCalled() // white background, so transparent PNGs do not turn black
    expect(draw).toHaveBeenCalledWith(expect.anything(), 0, 0, 1600, 1200)
    expect(close).toHaveBeenCalled()
  })

  it('returns the original when the browser cannot decode it', async () => {
    vi.stubGlobal('createImageBitmap', vi.fn().mockRejectedValue(new Error('unsupported')))
    const heic = fakeImage('p.heic', 'image/heic', 3_000_000)
    expect(await shrinkImage(heic)).toBe(heic)
  })

  it('returns the original when the canvas gives nothing back', async () => {
    vi.stubGlobal('createImageBitmap', vi.fn().mockResolvedValue({ width: 4000, height: 3000, close: vi.fn() }))
    stubCanvas(null)
    const big = fakeImage('big.jpg', 'image/jpeg', 6_000_000)
    expect(await shrinkImage(big)).toBe(big)
  })
})