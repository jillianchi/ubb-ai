import { useState } from 'react'
import { useApp } from '../context/AppContext'

function ListingDetailModal({ listing, onClose }) {
  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4"
      style={{ background: 'rgba(0,0,0,0.35)' }}
      onClick={onClose}
    >
      <div
        className="bg-white rounded-2xl max-w-xl w-full max-h-[85vh] overflow-y-auto p-6 space-y-5"
        style={{ boxShadow: '0 20px 60px rgba(0,0,0,0.15)' }}
        onClick={e => e.stopPropagation()}
      >
        <div className="flex items-start justify-between gap-4">
          <h3 className="text-[15px] font-semibold text-gray-900 leading-snug">{listing.title}</h3>
          <button
            onClick={onClose}
            className="text-gray-300 hover:text-gray-500 transition-colors shrink-0 text-lg leading-none mt-0.5"
          >
            ✕
          </button>
        </div>

        <p className="text-[13px] text-gray-600 leading-relaxed">{listing.description}</p>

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

        {(listing.priceRange || listing.targetAudience) && (
          <div className="grid grid-cols-2 gap-4">
            {listing.priceRange && (
              <div>
                <p className="text-[11px] font-semibold uppercase tracking-widest text-gray-400 mb-1">
                  Price Range
                </p>
                <p className="text-[13px] text-gray-700">{listing.priceRange}</p>
              </div>
            )}
            {listing.targetAudience && (
              <div>
                <p className="text-[11px] font-semibold uppercase tracking-widest text-gray-400 mb-1">
                  Target Audience
                </p>
                <p className="text-[13px] text-gray-700">{listing.targetAudience}</p>
              </div>
            )}
          </div>
        )}

        {listing.keywords?.length > 0 && (
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-widest text-gray-400 mb-2">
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
        )}

        <div className="pt-3 flex items-center justify-between" style={{ borderTop: '1px solid #f3f4f6' }}>
          <p className="text-[12px] text-gray-400">
            {listing.date} · 🪙 {(listing.costCents / 100).toFixed(4)}
          </p>
          <button
            onClick={onClose}
            className="text-[13px] bg-gray-100 hover:bg-gray-200 text-gray-600 px-4 py-2 rounded-lg transition-colors"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  )
}

export default function ListingHistory() {
  const { listings } = useApp()
  const [selected, setSelected] = useState(null)

  if (listings.length === 0) return null

  return (
    <div className="space-y-3">
      <h2 className="text-[13px] font-semibold text-gray-400 uppercase tracking-widest">
        Previous Listings
      </h2>

      <div className="space-y-2">
        {listings.map(listing => (
          <button
            key={listing.id}
            onClick={() => setSelected(listing)}
            className="w-full text-left bg-white rounded-xl px-4 py-3.5 hover:shadow-md transition-shadow"
            style={{ boxShadow: '0 1px 2px rgba(0,0,0,0.04), 0 2px 8px rgba(0,0,0,0.03)' }}
          >
            <div className="flex items-center justify-between gap-4">
              <div className="min-w-0">
                <p className="text-[13px] font-medium text-gray-800 truncate">{listing.title}</p>
                <p className="text-[12px] text-gray-400 mt-0.5">{listing.date}</p>
              </div>
              <span className="shrink-0 text-[12px] text-amber-600 bg-amber-50 px-2 py-0.5 rounded-full">
                💳 ${((listing.costCents || 0) / 100).toFixed(4)}
              </span>
            </div>
          </button>
        ))}
      </div>

      {selected && <ListingDetailModal listing={selected} onClose={() => setSelected(null)} />}
    </div>
  )
}
