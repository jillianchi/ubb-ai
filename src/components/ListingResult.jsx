import { useState } from 'react'
import { useApp } from '../context/AppContext'

export default function ListingResult({ listing, costCents, onRegenerate }) {
  const { saveListing } = useApp()
  const [copied, setCopied] = useState(false)
  const [saved, setSaved] = useState(false)

  function handleCopy() {
    const text = [
      listing.title,
      '',
      listing.description,
      '',
      'Key Features:',
      ...listing.features.map(f => `• ${f}`),
      '',
      `Price Range: ${listing.priceRange}`,
      `Target Audience: ${listing.targetAudience}`,
      `Keywords: ${listing.keywords.join(', ')}`,
    ].join('\n')

    navigator.clipboard.writeText(text)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  function handleSave() {
    saveListing({
      ...listing,
      date: new Date().toISOString().split('T')[0],
      costCents,
    })
    setSaved(true)
  }

  return (
    <div
      className="bg-white rounded-xl p-6 space-y-5"
      style={{ boxShadow: '0 1px 2px rgba(0,0,0,0.04), 0 4px 16px rgba(0,0,0,0.05)' }}
    >
      {/* Header */}
      <div className="flex items-start justify-between gap-4">
        <h3 className="text-[15px] font-semibold text-gray-900 leading-snug">{listing.title}</h3>
        <span className="shrink-0 text-[12px] font-medium text-emerald-700 bg-emerald-50 px-2.5 py-1 rounded-full">
          {listing.priceRange}
        </span>
      </div>

      {/* Description */}
      <p className="text-[13px] text-gray-600 leading-relaxed">{listing.description}</p>

      {/* Key Features */}
      <div>
        <p className="text-[11px] font-semibold uppercase tracking-widest text-gray-400 mb-2.5">
          Key Features
        </p>
        <ul className="space-y-1.5">
          {listing.features.map((f, i) => (
            <li key={i} className="flex items-start gap-2 text-[13px] text-gray-700">
              <span className="mt-0.5 text-indigo-400 shrink-0 text-[10px]">◆</span>
              {f}
            </li>
          ))}
        </ul>
      </div>

      {/* Target audience + Keywords */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-1">
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-widest text-gray-400 mb-1.5">
            Target Audience
          </p>
          <p className="text-[13px] text-gray-600">{listing.targetAudience}</p>
        </div>
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-widest text-gray-400 mb-1.5">
            SEO Keywords
          </p>
          <div className="flex flex-wrap gap-1.5">
            {listing.keywords.map((k, i) => (
              <span key={i} className="text-[12px] bg-gray-100 text-gray-500 px-2.5 py-0.5 rounded-full">
                {k}
              </span>
            ))}
          </div>
        </div>
      </div>

      {/* Footer */}
      <div
        className="flex items-center justify-between gap-2 pt-4"
        style={{ borderTop: '1px solid #f3f4f6' }}
      >
        <p className="text-[12px] text-gray-400">💳 ${(costCents / 100).toFixed(4)} used</p>

        <div className="flex items-center gap-1">
          <button
            onClick={onRegenerate}
            className="text-[12px] text-gray-500 hover:text-gray-700 px-3 py-1.5 rounded-lg hover:bg-gray-100 transition-colors"
          >
            Regenerate 🔄
          </button>
          <button
            onClick={handleSave}
            disabled={saved}
            className="text-[12px] text-indigo-600 hover:text-indigo-700 px-3 py-1.5 rounded-lg hover:bg-indigo-50 transition-colors disabled:opacity-40"
          >
            {saved ? 'Saved ✓' : 'Save listing'}
          </button>
          <button
            onClick={handleCopy}
            className="text-[12px] bg-gray-100 hover:bg-gray-200 text-gray-600 px-3 py-1.5 rounded-lg transition-colors"
          >
            {copied ? 'Copied ✓' : 'Copy'}
          </button>
        </div>
      </div>
    </div>
  )
}
