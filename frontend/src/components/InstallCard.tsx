import { useInstallPrompt } from '../hooks/useInstallPrompt'
import { isInstalled, isIos } from '../lib/push'
import Button from './Button'
import Card from './Card'

export default function InstallCard() {
  const { canInstall, install } = useInstallPrompt()

  return (
    <Card className="space-y-3">
      <h2 className="font-display text-xl font-bold">Install the app</h2>
      {isInstalled() ? (
        <p className="text-sm">The app is already installed on this device.</p>
      ) : canInstall ? (
        <>
          <p className="text-sm text-muted">Add Health Tracker to your home screen or desktop.</p>
          <Button className="w-full" onClick={() => void install()}>
            Install app
          </Button>
        </>
      ) : isIos() ? (
         <p className="text-sm">On iPhone or iPad, open the Share menu and choose Add to Home Screen.</p>
      ) : (
        <p className="text-sm text-muted">
          Your browser's menu may offer "Install app" or "Add to Home Screen". Some browsers do not support
          installing.
        </p>
      )}
    </Card>
  )
}