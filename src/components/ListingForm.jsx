import { useState } from 'react'
import { useApp } from '../context/AppContext'
import ListingResult from './ListingResult'

const STYLES = ['Professional', 'Casual', 'Premium', 'Marketplace']

// Fake AI-generated listings, one per style — replace with real POST /generate response
const FAKE_LISTINGS = {
  Professional: {
    title: 'PureSound Pro X — Premium Wireless Noise-Cancelling Headphones',
    description:
      'The PureSound Pro X represents the pinnacle of personal audio engineering. Featuring industry-leading noise cancellation and 30-hour battery life, these headphones are engineered to deliver uncompromising performance in any environment — from the open-plan office to the airport lounge.',
    features: [
      '30-hour battery life with fast-charge (10 min = 3 hrs playback)',
      'Industry-leading active noise cancellation with 3 adjustable levels',
      'Bluetooth 5.3 with multipoint pairing — connect to 2 devices simultaneously',
      'Ultra-soft memory foam ear cushions for extended-wear comfort',
      'Built-in voice assistant support (Alexa, Google Assistant, Siri)',
    ],
    priceRange: '$149.99 – $179.99',
    targetAudience: 'Business professionals, remote workers, and frequent travellers aged 28–45',
    keywords: ['wireless headphones', 'noise cancelling', 'professional audio', 'bluetooth headset'],
  },
  Casual: {
    title: 'PureSound Pro X Headphones — Hear the Difference!',
    description:
      "Say goodbye to distractions and hello to your new favourite headphones! The PureSound Pro X makes it incredibly easy to lose yourself in music, podcasts, or calls — wherever life takes you. Seriously, once you try them, you won't go back.",
    features: [
      'Insane 30-hour battery — lasts all day and then some!',
      'Smart noise cancellation that actually works in noisy places',
      'Connect to your phone AND laptop at the same time',
      "Super comfy ear cushions — you'll forget you're wearing them",
      'Works with Alexa, Google, and Siri out of the box',
    ],
    priceRange: '$149.99 – $179.99',
    targetAudience: 'Music lovers, students, and remote workers aged 18–35',
    keywords: ['headphones', 'wireless', 'noise cancelling', 'music', 'bluetooth'],
  },
  Premium: {
    title: "PureSound Pro X — The Connoisseur's Choice in Wireless Audio",
    description:
      "For those who refuse to compromise on sound quality. The PureSound Pro X fuses audiophile-grade drivers with state-of-the-art noise cancellation technology, delivering a listening experience that transcends the ordinary.",
    features: [
      'Hi-Res Audio certified with 40mm custom-tuned neodymium drivers',
      '30-hour premium playback with USB-C fast charging',
      'Adaptive ANC with ambient awareness mode — hear what matters',
      'Hand-stitched protein leather ear cushions with memory foam core',
      'Multipoint Bluetooth 5.3 — seamlessly switch between your premium devices',
    ],
    priceRange: '$179.99 – $199.99',
    targetAudience: 'Audiophiles, high-income professionals, and luxury consumers aged 30–50',
    keywords: ['premium headphones', 'audiophile', 'hi-res audio', 'luxury audio', 'noise cancelling'],
  },
  Marketplace: {
    title: 'PureSound Pro X Wireless Headphones | 30Hr Battery | ANC | BT 5.3',
    description:
      'PureSound Pro X wireless over-ear headphones with active noise cancellation. 30-hour battery life, Bluetooth 5.3, multipoint pairing. Compatible with all iOS and Android devices. Premium carrying case included.',
    features: [
      'Battery: 30 hours (5 min charge = 60 min playback)',
      'Connectivity: Bluetooth 5.3, 3.5mm aux jack, USB-C charging',
      'ANC: 3-level active noise cancellation + transparency mode',
      'Compatibility: iOS, Android, Windows, Mac — universal 3.5mm fallback',
      'In box: headphones, premium case, USB-C cable, 3.5mm cable',
    ],
    priceRange: '$129.99 – $149.99',
    targetAudience: 'Online shoppers comparing headphones across price points',
    keywords: ['PureSound Pro X', 'wireless headphones ANC', '30hr battery headphones', 'bluetooth over ear'],
  },
}

function Spinner() {
  return (
    <svg className="animate-spin h-3.5 w-3.5 text-white" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
      <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
      <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
    </svg>
  )
}

export default function ListingForm() {
  const { spendBalance, logApiCall, balance } = useApp()
  const [description, setDescription] = useState('')
  const [style, setStyle] = useState('Professional')
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState(null)

  async function generate() {
    if (!description.trim() || loading) return

    setLoading(true)
    setResult(null)

    // TODO (Stripe Module — Workshop Step 2):
    // Replace this fake delay with a real POST /generate call:
    //
    // const res = await fetch('/generate', {
    //   method: 'POST',
    //   headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
    //   body: JSON.stringify({ description, style }),
    // })
    // const data = await res.json()
    // if (data.error === 'insufficient_credits') { navigate('/buy-credits'); return }
    //
    // The Lambda handler (backend/app.py → handle_generate) will:
    //   1. Call Amazon Bedrock (Claude Sonnet 4.6) to generate the listing
    //   2. Call stripe.billing.MeterEvent.create() for input + output tokens
    //   3. Stripe Pricing Plan draws down the Credit Grant automatically
    //   4. Trigger off-session auto-reload if balance is below threshold
    await new Promise(resolve => setTimeout(resolve, 2000))

    // Simulate a cost between $0.50–$1.50 (50–150 cents)
    // TODO (AWS): replace with real costCents from the API response
    const costCents = Math.floor(Math.random() * 100) + 50
    const remainingCents = balance - costCents

    logApiCall({
      name: 'Generate Listing',
      method: 'POST',
      endpoint: '/generate',
      status: 200,
      source: 'Frontend',
      destination: 'Lambda → Bedrock',
      request: {
        description: description.length > 80 ? description.substring(0, 80) + '…' : description,
        style,
      },
      response: {
        title: FAKE_LISTINGS[style].title,
        costCents,
        costDollars: (costCents / 100).toFixed(4),
        remainingCents,
        model: 'us.anthropic.claude-sonnet-4.6',
      },
    })

    spendBalance(costCents)
    setResult({ listing: FAKE_LISTINGS[style], costCents })
    setLoading(false)
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold text-gray-900 tracking-tight">
          Generate a Product Listing
        </h1>
        <p className="mt-1 text-[13px] text-gray-500">
          Describe your product and let AI write a compelling listing.
        </p>
      </div>

      <div
        className="bg-white rounded-xl p-5 space-y-4"
        style={{ boxShadow: '0 1px 2px rgba(0,0,0,0.04), 0 4px 16px rgba(0,0,0,0.04)' }}
      >
        <textarea
          value={description}
          onChange={e => setDescription(e.target.value)}
          placeholder="Describe your product... e.g. Wireless noise-cancelling headphones with 30-hour battery life"
          rows={4}
          className="w-full rounded-lg bg-gray-50 px-4 py-3 text-[14px] text-gray-900 placeholder-gray-400 focus:bg-white focus:outline-none resize-none transition-colors"
          style={{ border: '1px solid transparent' }}
          onFocus={e => (e.target.style.border = '1px solid #6366f1')}
          onBlur={e => (e.target.style.border = '1px solid transparent')}
        />

        <div className="flex items-center gap-3">
          <div className="flex items-center gap-2">
            <label className="text-[13px] text-gray-500 whitespace-nowrap">Style</label>
            <select
              value={style}
              onChange={e => setStyle(e.target.value)}
              className="bg-gray-50 border-0 rounded-lg px-3 py-2 text-[13px] text-gray-700 focus:outline-none focus:ring-2 focus:ring-indigo-500/30"
            >
              {STYLES.map(s => (
                <option key={s} value={s}>{s}</option>
              ))}
            </select>
          </div>

          <button
            onClick={generate}
            disabled={loading || !description.trim()}
            className="flex items-center gap-2 bg-indigo-600 hover:bg-indigo-700 disabled:opacity-50 disabled:cursor-not-allowed text-white text-[13px] font-medium px-4 py-2 rounded-lg transition-colors"
          >
            {loading && <Spinner />}
            {loading ? 'Generating…' : 'Generate Listing ✨'}
          </button>
        </div>
      </div>

      {result && (
        <ListingResult
          listing={result.listing}
          costCents={result.costCents}
          onRegenerate={generate}
        />
      )}
    </div>
  )
}
