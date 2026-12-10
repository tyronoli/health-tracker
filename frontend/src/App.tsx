import { Navigate, Route, Routes } from 'react-router'
import AppLayout from './components/AppLayout'
import RequireAuth from './components/RequireAuth'
import AppearancePage from './pages/AppearancePage'
import LoginPage from './pages/LoginPage'
import RegisterPage from './pages/RegisterPage'
import TodayPage from './pages/TodayPage'
import MedicationDetailPage from './pages/MedicationDetailPage'
import NewMedicationPage from './pages/NewMedicationPage'
import MedicationsPage from './pages/MedicationsPage'
import CarePage from './pages/CarePage'
import HistoryPage from './pages/HistoryPage'
import AppointmentDetailPage from './pages/AppointmentDetailPage'
import NewAppointmentPage from './pages/NewAppointmentPage'
import AppointmentsPage from './pages/AppointmentsPage'
import SettingsPage from './pages/SettingsPage'
import ForgotPasswordPage from './pages/ForgotPasswordPage'
import ResetPasswordPage from './pages/ResetPasswordPage'
import HealthPage from './pages/HealthPage'
import NotificationsSettingsPage from './pages/NotificationsSettingsPage'
import DataSettingsPage from './pages/DataSettingsPage'
import AccountSettingsPage from './pages/AccountSettingsPage'
import ProfilePage from './pages/ProfilePage'

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      <Route path="/reset-password" element={<ResetPasswordPage />} />
      <Route element={<RequireAuth />}>
        <Route element={<AppLayout />}>
          <Route index element={<TodayPage />} />
          <Route path="medications" element={<MedicationsPage />} />
          <Route path="health" element={<HealthPage />} />
          <Route path="medications/new" element={<NewMedicationPage />} />
          <Route path="medications/:id" element={<MedicationDetailPage />} />
          <Route path="appointments" element={<AppointmentsPage />} />
          <Route path="appointments/new" element={<NewAppointmentPage />} />
          <Route path="appointments/:id" element={<AppointmentDetailPage />} />
          <Route path="history" element={<HistoryPage />} />
          <Route path="care" element={<CarePage />} />
          <Route path="profile" element={<ProfilePage />} />
          <Route path="settings" element={<SettingsPage />} />
          <Route path="settings/notifications" element={<NotificationsSettingsPage />} />
          <Route path="settings/appearance" element={<AppearancePage />} />
          <Route path="settings/data" element={<DataSettingsPage />} />
          <Route path="settings/account" element={<AccountSettingsPage />} />
          <Route path="settings/appearance" element={<AppearancePage />} />
        </Route>
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}