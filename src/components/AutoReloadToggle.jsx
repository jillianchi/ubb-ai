import { useApp } from '../context/AppContext'

export default function AutoReloadToggle() {
  const { autoReload, setAutoReload, logApiCall } = useApp()

  function handleToggle() {
    const newEnabled = !autoReload.enabled
    const newSettings = { ...autoReload, enabled: newEnabled }
    setAutoReload(newSettings)

    // TODO (Stripe Module — Workshop Step 3):
    // Replace with a real POST /auto-reload call:
    //   await fetch('/auto-reload', { method: 'POST', body: JSON.stringify(newSettings) })
    //
    // When enabled, the Lambda handle_generate() calls stripe.PaymentIntent.create()
    // with off_session=True using the card saved during Checkout.
    // The payment method is saved via setup_future_usage: 'off_session' in handle_checkout().
    logApiCall({
      name: 'Toggle Auto-Reload',
      method: 'POST',
      endpoint: '/auto-reload',
      status: 200,
      source: 'Frontend',
      destination: 'Lambda',
      request: {
        enabled: newEnabled,
        threshold: autoReload.threshold,
        reloadCents: autoReload.reloadCents,
      },
      response: { success: true },
    })
  }

  function updateField(patch) {
    setAutoReload(prev => ({ ...prev, ...patch }))
  }

  return (
    <div
      className="bg-white rounded-xl p-6 space-y-5"
      style={{ boxShadow: '0 1px 2px rgba(0,0,0,0.04), 0 4px 16px rgba(0,0,0,0.04)' }}
    >
      {/* Toggle row */}
      <div className="flex items-start justify-between gap-4">
        <div className="space-y-1">
          <h3 className="text-[14px] font-semibold text-gray-900">Auto-reload balance</h3>
          <p className="text-[13px] text-gray-500 leading-relaxed">
            Automatically top up when your balance runs low, using your saved payment
            method.
          </p>
        </div>

        <button
          role="switch"
          aria-checked={autoReload.enabled}
          onClick={handleToggle}
          className={`relative shrink-0 w-10 h-5 rounded-full transition-colors focus:outline-none ${
            autoReload.enabled ? 'bg-indigo-600' : 'bg-gray-200'
          }`}
        >
          <span
            className={`absolute top-0.5 left-0.5 w-4 h-4 bg-white rounded-full shadow-sm transition-transform ${
              autoReload.enabled ? 'translate-x-5' : 'translate-x-0'
            }`}
          />
        </button>
      </div>

      {autoReload.enabled && (
        <div className="pt-4 space-y-4" style={{ borderTop: '1px solid #f3f4f6' }}>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div className="space-y-1.5">
              <label className="text-[12px] font-medium text-gray-600 block">
                Reload when balance drops below
              </label>
              <div className="flex items-center gap-2">
                <input
                  type="number"
                  min={1}
                  max={500}
                  value={autoReload.threshold}
                  onChange={e => updateField({ threshold: parseInt(e.target.value) || 1 })}
                  className="w-20 bg-gray-50 rounded-lg px-3 py-2 text-[13px] text-gray-900 focus:outline-none focus:ring-2 focus:ring-indigo-500/30 border-0"
                />
                <span className="text-[13px] text-gray-500">dollars</span>
              </div>
            </div>

            <div className="space-y-1.5">
              <label className="text-[12px] font-medium text-gray-600 block">Reload amount</label>
              <div className="flex items-center gap-2">
                <span className="text-[13px] text-gray-400">$</span>
                <input
                  type="number"
                  min="1"
                  step="1"
                  value={autoReload.reloadCents ? autoReload.reloadCents / 100 : ''}
                  onChange={e => updateField({ reloadCents: Math.round(parseFloat(e.target.value || 0) * 100) })}
                  placeholder="10"
                  className="flex-1 bg-gray-50 rounded-lg px-3 py-2 text-[13px] text-gray-900 focus:outline-none focus:ring-2 focus:ring-indigo-500/30 border-0"
                />
              </div>
            </div>
          </div>

          {/* Saved payment method */}
          <div
            className="flex items-center justify-between px-4 py-3 rounded-xl bg-gray-50"
          >
            <div>
              <p className="text-[11px] text-gray-400 font-medium">Saved payment method</p>
              <p className="text-[13px] font-medium text-gray-800 mt-0.5">Visa •••• 4242</p>
            </div>
            {/* TODO: Wire up to Stripe Customer Portal or payment method update flow */}
            <button className="text-[12px] font-medium text-indigo-600 hover:text-indigo-700 transition-colors">
              Change
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
