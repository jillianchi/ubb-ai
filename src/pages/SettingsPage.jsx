import AutoReloadToggle from '../components/AutoReloadToggle'

export default function SettingsPage() {
  return (
    <div className="max-w-2xl space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-gray-900">Settings</h2>
        <p className="mt-1 text-sm text-gray-500">Manage your account preferences.</p>
      </div>
      <AutoReloadToggle />
    </div>
  )
}
