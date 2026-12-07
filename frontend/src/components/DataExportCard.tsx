import { useMutation } from '@tanstack/react-query'
import { exportMyData } from '../api/auth'
import { toApiError } from '../api/client'
import Button from './Button'
import Card from './Card'

/** Fetch the data, then hand it to the browser as a file. Errors show here, not in a download. */
async function downloadExport() {
  const data = await exportMyData()
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = `health-tracker-export-${new Date().toISOString().slice(0, 10)}.json`
  link.click()
  URL.revokeObjectURL(url)
}

export default function DataExportCard() {
  const exporting = useMutation({ mutationFn: downloadExport })
  const error = exporting.error ? toApiError(exporting.error) : null

  return (
    <Card>
      <h2 className="font-display text-xl font-bold">Your data</h2>
      <p className="mt-1 text-sm text-muted">
        Download a copy of your medications, doses, appointments and settings. The file contains
        health information, so keep it somewhere safe.
      </p>
      <Button
        variant="secondary"
        className="mt-3 w-full"
        disabled={exporting.isPending}
        onClick={() => exporting.mutate()}
      >
        Download my data
      </Button>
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