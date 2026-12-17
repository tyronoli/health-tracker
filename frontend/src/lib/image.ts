/** Shrinks photos in the browser before upload, so phone photos stay far below the 5 MB limit. */

export const MAX_EDGE = 1600
const QUALITY = 0.85
const KEEP_BELOW_BYTES = 300_000

export function targetSize(width: number, height: number, maxEdge: number) {
  const longest = Math.max(width, height)
  if (longest <= maxEdge) return { width, height }
  const scale = maxEdge / longest
  return { width: Math.round(width * scale), height: Math.round(height * scale) }
}

function toBlob(canvas: HTMLCanvasElement): Promise<Blob | null> {
  return new Promise((resolve) => canvas.toBlob(resolve, 'image/jpeg', QUALITY))
}

/**
 * Returns a smaller JPEG for a big image, or the same file when there is nothing to gain:
 * PDFs, small images, and anything the browser cannot decode (the server then decides).
 */
export async function shrinkImage(file: File): Promise<File> {
  if (!file.type.startsWith('image/')) return file
  try {
    const bitmap = await createImageBitmap(file) // applies the photo's rotation
    try {
      const { width, height } = targetSize(bitmap.width, bitmap.height, MAX_EDGE)
      const alreadySmall =
        width === bitmap.width && height === bitmap.height && file.size <= KEEP_BELOW_BYTES
      if (alreadySmall) return file

      const canvas = document.createElement('canvas')
      canvas.width = width
      canvas.height = height
      const context = canvas.getContext('2d')
      if (!context) return file
      context.fillStyle = '#ffffff' // JPEG has no transparency
      context.fillRect(0, 0, width, height)
      context.drawImage(bitmap, 0, 0, width, height)

      const blob = await toBlob(canvas)
      if (!blob || blob.size >= file.size) return file
      const name = file.name.replace(/\.[^.]*$/, '') || 'photo'
      return new File([blob], `${name}.jpg`, { type: 'image/jpeg' })
    } finally {
      bitmap.close()
    }
  } catch {
    return file
  }
}