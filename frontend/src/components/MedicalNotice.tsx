/** The "tracker only" notice (UI-4). Shown on every screen, so nobody mistakes the app for advice. */
export default function MedicalNotice({ className = '' }: { className?: string }) {
  return (
    <p className={`text-center text-xs text-muted ${className}`}>
      Tracker only. This app does not give medical advice. Ask your doctor or pharmacist about your
      medicines.
    </p>
  )
}