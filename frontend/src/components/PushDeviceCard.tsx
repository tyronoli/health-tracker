import { describePushError, usePushDevice } from '../hooks/usePushDevice'
import Button from './Button'
import Card from './Card'
import QueryError from './QueryError'
import StatusTag from './StatusTag'

function Problem({ error }: { error: unknown }) {
  return (
    <p role="alert" className="rounded-xl bg-missed-bg px-3 py-2 text-sm text-missed-ink">
      {describePushError(error)}
    </p>
  )
}

export default function PushDeviceCard() {
  const { state, enable, disable, test, retry } = usePushDevice()

  return (
    <Card className="space-y-3">
      <h2 className="font-display text-xl font-bold">This device</h2>
      <p className="text-sm text-muted">
        Notifications pop up even when the app is closed. Each phone or computer is set up separately.
      </p>

      {state === 'loading' && <p className="text-muted">Checking this device…</p>}
      {state === 'error' && <QueryError message="We couldn't check this device." onRetry={retry} />}
      {state === 'unsupported' && (
        <p className="text-sm">This browser can't show push notifications. Email reminders still work.</p>
      )}
      {state === 'needs-install' && (
        <p className="text-sm">
          On iPhone and iPad, install the app first: tap Share, then Add to Home Screen, and open it from
          there.
        </p>
      )}
      {state === 'denied' && (
        <p className="text-sm">
          Notifications are blocked for this site. Allow them in your browser's site settings, then reload
          this page.
        </p>
      )}

      {state === 'off' && (
        <>
          <Button className="w-full" disabled={enable.isPending} onClick={() => enable.mutate()}>
            Turn on notifications on this device
          </Button>
          {enable.isError && <Problem error={enable.error} />}
        </>
      )}

      {state === 'on' && (
        <>
          <StatusTag status="taken">On for this device</StatusTag>
          <div className="flex flex-wrap gap-2">
            <Button variant="secondary" disabled={test.isPending} onClick={() => test.mutate()}>
              Send a test notification
            </Button>
            <Button variant="secondary" disabled={disable.isPending} onClick={() => disable.mutate()}>
              Turn off on this device
            </Button>
          </div>
          {test.isSuccess && (
            <p role="status" className="text-sm text-taken-ink">
              {`Test sent to ${test.data.sent} ${test.data.sent === 1 ? 'device' : 'devices'}.`}
            </p>
          )}
          {test.isError && <Problem error={test.error} />}
          {disable.isError && <Problem error={disable.error} />}
        </>
      )}
    </Card>
  )
}