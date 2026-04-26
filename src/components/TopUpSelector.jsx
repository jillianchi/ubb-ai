import { useState } from 'react'
import { useApp } from '../context/AppContext'

const PRESETS = [500, 1000, 1500]  // cents: $5, $10, $15

function Toast({ message, onDismiss }) {
  return (
    <div
      className="fixed bottom-6 right-6 bg-gray-900 text-white text-[13px] px-4 py-3 rounded-xl flex items-center gap-3 z-50"
      style={{ boxShadow: '0 8px 32px rgba(0,0,0,0.2)' }}
    >
      <span>{message}</span>
      <button onClick={onDismiss} className="text-gray-500 hover:text-white transition-colors">✕</button>
    </div>
  )
}

export default function TopUpSelector() {
  const { addBalance, logApiCall } = useApp()
  const [selected, setSelected] = useState(null)   // cents
  const [custom, setCustom] = useState('')
  const [loading, setLoading] = useState(false)
  const [toast, setToast] = useState(null)

  const amountCents = selected ?? (custom ? Math.round(parseFloat(custom) * 100) : null)
  const isValid = amountCents && amountCents >= 100

  async function handleTopUp() {
    if (!isValid) return
    setLoading(true)

    // TODO (Stripe Module): Replace with real Checkout session call:
    // const res = await fetch('/checkout', {
    //   method: 'POST',
    //   headers: { 'Content-Type': 'application/json' },
    //   body: JSON.stringify({ amount_cents: amountCents }),
    // })
    // const { url } = await res.json()
    // window.location.href = url
    await new Promise(resolve => setTimeout(resolve, 1500))

    const fakeSessionId = `cs_test_${Math.random().toString(36).substring(2, 18)}`
    logApiCall({
      name: 'Create Checkout Session',
      method: 'POST',
      endpoint: '/checkout',
      status: 200,
      source: 'Frontend',
      destination: 'Lambda → Stripe',
      request: { amount_cents: amountCents },
      response: {
        sessionId: fakeSessionId,
        url: `https://checkout.stripe.com/pay/${fakeSessionId}`,
      },
    })

    addBalance(amountCents)
    setLoading(false)
    setToast(`Top-up successful! 🎉 Added $${(amountCents / 100).toFixed(2)} to your balance.`)
    setTimeout(() => setToast(null), 4000)
    setSelected(null)
    setCustom('')
  }

  return (
    <div className="space-y-5 max-w-sm">

      {/* Preset amounts */}
      <div>
        <p className="text-[12px] font-medium text-gray-500 mb-2">Quick top-up</p>
        <div className="flex gap-2">
          {PRESETS.map(cents => (
            <button
              key={cents}
              onClick={() => { setSelected(cents); setCustom('') }}
              className={`flex-1 py-2.5 rounded-lg text-[13px] font-medium transition-colors ${
                selected === cents
                  ? 'bg-indigo-600 text-white'
                  : 'bg-white text-gray-700 hover:bg-gray-50'
              }`}
              style={{ boxShadow: '0 1px 2px rgba(0,0,0,0.06), 0 2px 8px rgba(0,0,0,0.04)' }}
            >
              ${cents / 100}
            </button>
          ))}
        </div>
      </div>

      {/* Custom amount */}
      <div>
        <p className="text-[12px] font-medium text-gray-500 mb-2">Custom amount</p>
        <div className="flex items-center gap-2">
          <span className="text-[14px] text-gray-400">$</span>
          <input
            type="number"
            min="1"
            step="1"
            placeholder="0.00"
            value={custom}
            onChange={e => { setCustom(e.target.value); setSelected(null) }}
            className="flex-1 bg-white rounded-lg px-3 py-2.5 text-[13px] text-gray-900 focus:outline-none focus:ring-2 focus:ring-indigo-500/30"
            style={{ boxShadow: '0 1px 2px rgba(0,0,0,0.06)' }}
          />
        </div>
      </div>

      {/* Top up button */}
      <button
        onClick={handleTopUp}
        disabled={!isValid || loading}
        className="w-full py-2.5 bg-indigo-600 hover:bg-indigo-700 disabled:opacity-40 disabled:cursor-not-allowed text-white text-[13px] font-medium rounded-lg transition-colors"
      >
        {loading
          ? 'Processing…'
          : isValid
          ? `Top up $${(amountCents / 100).toFixed(2)}`
          : 'Select an amount'}
      </button>

      <p className="text-[12px] text-gray-400 text-center">
        💳 Powered by Stripe · Adaptive Pricing for SGD, MYR, IDR, JPY, THB
      </p>

      {toast && <Toast message={toast} onDismiss={() => setToast(null)} />}
    </div>
  )
}
