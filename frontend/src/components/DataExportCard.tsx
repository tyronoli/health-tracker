import { useMutation } from '@tanstack/react-query'
import { exportMyData, exportMyDataExcel } from '../api/auth'
import { toApiError } from '../api/client'
import Button from './Button'
import Card from './Card'

type Kind = 'json' | 'excel'

/** Hand a file to the browser as a download. */
function saveFile(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  link.click()
  URL.revokeObjectURL(url)
}

const today = () => new Date().toISOString().slice(0, 10)

/** Fetch first, then download, so an error (such as a 429) shows here and not inside a file. */
async function download(kind: Kind) {
  if (kind === 'excel') {
    saveFile(await exportMyDataExcel(), `health-tracker-export-${today()}.xlsx`)
    return
  }
  const data = await exportMyData()
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })
  saveFile(blob, `health-tracker-export-${today()}.json`)
}

export default function DataExportCard() {
  const exporting = useMutation({ mutationFn: download })
  const error = exporting.error ? toApiError(exporting.error) : null

  return (
    <Card>
      <h2 className="font-display text-xl font-bold">Your data</h2>
      <p className="mt-1 text-sm text-muted">
        Download a copy of your medications, doses, appointments and settings. Excel is easiest to
        read. JSON is the complete copy for other programs. The file contains health information,
        so keep it somewhere safe.
      </p>
      <div className="mt-3 flex gap-2">
        <Button
          variant="secondary"
          className="flex-1"
          disabled={exporting.isPending}
          onClick={() => exporting.mutate('excel')}
        >
          Download as Excel
        </Button>
        <Button
          variant="secondary"
          className="flex-1"
          disabled={exporting.isPending}
          onClick={() => exporting.mutate('json')}
        >
          Download as JSON
        </Button>
      </div>
      {error && (
        <p role="alert" className="mt-3 rounded-xl bg-missed-bg px-3 py-2 text-sm text-missed-ink">
          {error.message}
        </p>
      )}
      {exporting.isSuccess && (
        <p role="status" className="mt-3 text-sm text-taken-ink">
          Your file was downloaded.
        </p>
      )}
    </Card>
  )
}