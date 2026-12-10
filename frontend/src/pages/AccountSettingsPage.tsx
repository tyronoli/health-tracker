import Button from '../components/Button'
import Card from '../components/Card'
import DeleteAccountCard from '../components/DeleteAccountCard'
import PasswordChangeForm from '../components/PasswordChangeForm'
import SettingsSection from '../components/SettingsSection'
import { useAuth } from '../context/auth-context'

export default function AccountSettingsPage() {
  const { logout } = useAuth()
  return (
    <SettingsSection title="Account">
      <PasswordChangeForm />
      <Card>
        <h2 className="font-display text-xl font-bold">Log out</h2>
        <p className="mt-1 text-sm text-muted">Sign out of this device.</p>
        <Button variant="secondary" className="mt-3 w-full" onClick={() => void logout()}>
          Log out
        </Button>
      </Card>
      <DeleteAccountCard />
    </SettingsSection>
  )
}