import { Link } from 'react-router-dom'
import { useApp } from '../context/AppContext'

export default function WelcomeBanner() {
  const { showWelcomeBanner, setShowWelcomeBanner } = useApp()

  if (!showWelcomeBanner) return null

  return (
    <div
      className="flex items-center justify-between gap-4 bg-white rounded-xl px-5 py-3.5"
      style={{ boxShadow: '0 1px 2px rgba(0,0,0,0.04), 0 4px 16px rgba(0,0,0,0.04)' }}
    >
      <div className="flex items-center gap-3">
        <span className="text-lg leading-none">🎉</span>
        <p className="text-[13px] text-gray-600">
          Welcome to ListingBot!{' '}
          <Link
            to="/buy-credits"
            className="text-indigo-600 font-medium hover:text-indigo-700"
          >
            Buy credits to start generating listings →
          </Link>
        </p>
      </div>
      <button
        onClick={() => setShowWelcomeBanner(false)}
        className="text-gray-300 hover:text-gray-500 transition-colors shrink-0 text-sm leading-none"
        aria-label="Dismiss"
      >
        ✕
      </button>
    </div>
  )
}
