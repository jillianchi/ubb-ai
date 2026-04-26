import { useState } from 'react'
import { useApp } from '../context/AppContext'

function ApiCallEntry({ call }) {
  const [expanded, setExpanded] = useState(false)
  const isError = call.status >= 400

  return (
    <div className={`border-b border-white/5 ${expanded ? 'bg-white/[0.03]' : ''}`}>
      <button
        onClick={() => setExpanded(v => !v)}
        className="w-full text-left px-4 py-3 hover:bg-white/[0.04] transition-colors"
      >
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2 min-w-0">
            <span
              className={`text-xs font-mono font-bold shrink-0 ${
                isError ? 'text-red-400' : 'text-emerald-400'
              }`}
            >
              {call.status}
            </span>
            <span className="text-xs text-gray-500 font-mono shrink-0">{call.method}</span>
            <span className="text-xs text-gray-100 font-medium truncate">{call.name}</span>
          </div>
          <span className="text-xs text-gray-600 font-mono shrink-0">{call.time}</span>
        </div>
        <div className="mt-0.5 flex items-center gap-1 text-xs text-gray-600">
          <span>{call.source}</span>
          <span className="text-gray-700">→</span>
          <span>{call.destination}</span>
        </div>
      </button>

      {expanded && (
        <div className="px-4 pb-4 space-y-4">
          <div className="grid grid-cols-3 gap-3 text-xs pt-1">
            <div>
              <p className="text-gray-600 mb-1">Source</p>
              <p className="text-gray-300">{call.source}</p>
            </div>
            <div>
              <p className="text-gray-600 mb-1">Destination</p>
              <p className="text-gray-300">{call.destination}</p>
            </div>
            <div>
              <p className="text-gray-600 mb-1">Timestamp</p>
              <p className="text-gray-300">{call.time}</p>
            </div>
          </div>

          {call.request && (
            <div>
              <p className="text-xs font-semibold text-gray-600 mb-2 uppercase tracking-wider">
                Request
              </p>
              <pre className="text-xs text-emerald-300 bg-black/40 rounded-lg p-3 overflow-x-auto font-mono leading-relaxed">
                {JSON.stringify(call.request, null, 2)}
              </pre>
            </div>
          )}

          {call.response && (
            <div>
              <p className="text-xs font-semibold text-gray-600 mb-2 uppercase tracking-wider">
                Response
              </p>
              <pre className="text-xs text-sky-300 bg-black/40 rounded-lg p-3 overflow-x-auto font-mono leading-relaxed">
                {JSON.stringify(call.response, null, 2)}
              </pre>
            </div>
          )}
        </div>
      )}
    </div>
  )
}

const TABS = ['All', 'Webhooks', 'Errors']

export default function DebugPanel({ onClose }) {
  const { apiCalls, clearApiCalls } = useApp()
  const [tab, setTab] = useState('All')

  const filtered =
    tab === 'All'
      ? apiCalls
      : tab === 'Webhooks'
      ? apiCalls.filter(c => c.isWebhook)
      : apiCalls.filter(c => c.status >= 400)

  return (
    <div className="h-full flex flex-col bg-[#161616] text-white border-l border-white/10">
      {/* Header */}
      <div className="flex items-center justify-between px-3 py-2.5 border-b border-white/10 shrink-0">
        <div className="flex items-center gap-0.5">
          {TABS.map(t => (
            <button
              key={t}
              onClick={() => setTab(t)}
              className={`text-xs px-3 py-1.5 rounded-md transition-colors ${
                tab === t ? 'bg-white/10 text-white' : 'text-gray-500 hover:text-gray-300'
              }`}
            >
              {t}
            </button>
          ))}
        </div>

        <div className="flex items-center gap-1">
          {apiCalls.length > 0 && (
            <button
              onClick={clearApiCalls}
              title="Clear all"
              className="text-gray-600 hover:text-gray-300 transition-colors p-1.5 rounded"
            >
              <svg
                width="14"
                height="14"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
              >
                <polyline points="3 6 5 6 21 6" />
                <path d="M19 6l-1 14H6L5 6" />
                <path d="M10 11v6M14 11v6M9 6V4h6v2" />
              </svg>
            </button>
          )}
          <button
            onClick={onClose}
            aria-label="Close debug panel"
            className="text-gray-600 hover:text-gray-300 transition-colors p-1.5 rounded"
          >
            <svg
              width="14"
              height="14"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
            >
              <line x1="18" y1="6" x2="6" y2="18" />
              <line x1="6" y1="6" x2="18" y2="18" />
            </svg>
          </button>
        </div>
      </div>

      {/* Call list */}
      <div className="flex-1 overflow-y-auto">
        {filtered.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-full gap-2 px-6 text-center">
            <p className="text-sm text-gray-600">No API calls yet</p>
            <p className="text-xs text-gray-700 leading-relaxed">
              Generate a listing or buy credits to see the API calls here.
            </p>
          </div>
        ) : (
          filtered.map(call => <ApiCallEntry key={call.id} call={call} />)
        )}
      </div>
    </div>
  )
}
