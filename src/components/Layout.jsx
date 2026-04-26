import { useState } from 'react'
import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import CreditBalance from './CreditBalance'
import DebugPanel from './DebugPanel'
import { useApp } from '../context/AppContext'

const navLinkClass = ({ isActive }) =>
  `text-[13px] font-medium transition-colors px-1 ${
    isActive ? 'text-gray-900' : 'text-gray-400 hover:text-gray-600'
  }`

export default function Layout() {
  const { balance, userName, apiCalls } = useApp()
  const navigate = useNavigate()
  const [debugOpen, setDebugOpen] = useState(false)

  return (
    <div className="min-h-screen" style={{ background: '#f0eeeb' }}>
      {/* Nav */}
      <nav
        className="sticky top-0 z-10 bg-white flex items-center justify-between px-6 h-12"
        style={{ boxShadow: '0 1px 0 rgba(0,0,0,0.07)' }}
      >
        <div className="flex items-center gap-6">
          <NavLink to="/" className="text-[15px] font-semibold text-gray-900 tracking-tight">
            ListingBot
          </NavLink>
          <div className="flex items-center gap-4">
            <NavLink to="/" end className={navLinkClass}>
              Dashboard
            </NavLink>
            <NavLink to="/buy-credits" className={navLinkClass}>
              Buy Credits
            </NavLink>
            <NavLink to="/settings" className={navLinkClass}>
              Settings
            </NavLink>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <CreditBalance balance={balance} />

          <div className="flex items-center gap-1.5 pl-1">
            <div className="w-6 h-6 bg-indigo-100 text-indigo-600 rounded-full flex items-center justify-center text-[11px] font-bold select-none">
              {userName[0]}
            </div>
            <span className="text-[13px] text-gray-500 hidden sm:block">{userName}</span>
          </div>

          <button
            onClick={() => navigate('/login')}
            className="text-[13px] text-gray-400 hover:text-gray-600 px-2 py-1 rounded hover:bg-gray-50 transition-colors"
          >
            Sign out
          </button>

          {/* Debug toggle */}
          <button
            onClick={() => setDebugOpen(v => !v)}
            title="Toggle API debug panel"
            className={`relative p-1.5 rounded transition-colors ${
              debugOpen ? 'bg-gray-900 text-white' : 'text-gray-300 hover:text-gray-600 hover:bg-gray-50'
            }`}
          >
            <svg
              width="14"
              height="14"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
            >
              <circle cx="12" cy="12" r="3" />
              <path d="M12 1v4M12 19v4M4.22 4.22l2.83 2.83M16.95 16.95l2.83 2.83M1 12h4M19 12h4M4.22 19.78l2.83-2.83M16.95 7.05l2.83-2.83" />
            </svg>
            {apiCalls.length > 0 && !debugOpen && (
              <span className="absolute top-0.5 right-0.5 w-1.5 h-1.5 bg-indigo-500 rounded-full" />
            )}
          </button>
        </div>
      </nav>

      {/* Content */}
      <main className="max-w-3xl mx-auto w-full px-6 py-10">
        <Outlet />
      </main>

      {/* Debug panel */}
      <div
        className={`fixed top-0 right-0 bottom-0 w-[420px] z-20 transition-transform duration-300 ${
          debugOpen ? 'translate-x-0' : 'translate-x-full'
        }`}
        style={{ boxShadow: '-8px 0 32px rgba(0,0,0,0.12)' }}
      >
        <DebugPanel onClose={() => setDebugOpen(false)} />
      </div>
    </div>
  )
}
