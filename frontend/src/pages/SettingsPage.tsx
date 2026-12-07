import { Link } from 'react-router'
import Card from '../components/Card'
import InstallCard from '../components/InstallCard'
import NotificationSettingsForm from '../components/NotificationSettingsForm'
import PushDeviceCard from '../components/PushDeviceCard'
import PasswordChangeForm from '../components/PasswordChangeForm'
import DataExportCard from '../components/DataExportCard'
import DeleteAccountCard from '../components/DeleteAccountCard'

export default function SettingsPage() {
  return (
    <div className="space-y-4">
      <header>
        <p className="text-sm text-muted">Just for you</p>
        <h1 className="font-display text-3xl font-bold">Settings</h1>
      </header>

      <NotificationSettingsForm />
      <PushDeviceCard />
      <InstallCard />
      <PasswordChangeForm />
      <DataExportCard />
      <Card>
        <Link
          to="/settings/appearance"
          className="flex min-h-11 items-center justify-between font-semibold text-accent-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
        >
          Appearance
          <span aria-hidden="true">›</span>
        </Link>
      </Card>
      <DeleteAccountCard />
    </div>
  )
}