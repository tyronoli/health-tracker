import { useRef, type ChangeEvent } from 'react'
import { fieldError, toApiError } from '../api/client'
import type { Upload, UploadKind } from '../api/types'
import { useUploadFile } from '../hooks/useUploadFile'
import Button from './Button'

type Props = {
  kind: UploadKind
  profileId: number
  onUploaded: (upload: Upload) => void
  accept?: string // what "Choose file" offers
  camera?: boolean // show "Take photo" (opens the camera on phones)
}

export default function FilePicker({
  kind,
  profileId,
  onUploaded,
  accept = 'image/*,application/pdf',
  camera = true,
}: Props) {
  const upload = useUploadFile(profileId)
  const fileInput = useRef<HTMLInputElement>(null)
  const cameraInput = useRef<HTMLInputElement>(null)
  const error = upload.error ? toApiError(upload.error) : null
  const message = error ? (fieldError(error, 'file') ?? error.message) : null

function handleChange(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    event.target.value = ''
    if (file) upload.mutate({ file, kind }, { onSuccess: (data) => onUploaded(data) })
  }


  return (
    <div className="space-y-2">
      <div className="flex flex-wrap gap-2">
        {camera && (
          <>
            <input
              ref={cameraInput}
              type="file"
              accept="image/*"
              capture="environment"
              aria-label="Take a photo"
              className="hidden"
              onChange={handleChange}
            />
            <Button
              variant="secondary"
              disabled={upload.isPending}
              onClick={() => cameraInput.current?.click()}
            >
              Take photo
            </Button>
          </>
        )}
        <input
          ref={fileInput}
          type="file"
          accept={accept}
          aria-label="Choose a file"
          className="hidden"
          onChange={handleChange}
        />
        <Button variant="secondary" disabled={upload.isPending} onClick={() => fileInput.current?.click()}>
          Choose file
        </Button>
      </div>
      {upload.isPending && (
        <p role="status" className="text-sm text-muted">
          Uploading…
        </p>
      )}
      {message && (
        <p role="alert" className="rounded-xl bg-missed-bg px-3 py-2 text-sm text-missed-ink">
          {message}
        </p>
      )}
    </div>
  )
}