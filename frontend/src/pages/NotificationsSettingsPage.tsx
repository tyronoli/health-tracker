import InstallCard from '../components/InstallCard'
import NotificationSettingsForm from '../components/NotificationSettingsForm'
import PushDeviceCard from '../components/PushDeviceCard'
import SettingsSection from '../components/SettingsSection'

export default function NotificationsSettingsPage() {
  return (
    <SettingsSection title="Notifications">
      <NotificationSettingsForm />
      <PushDeviceCard />
      <InstallCard />
    </SettingsSection>
  )
}