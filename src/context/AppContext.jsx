import { createContext, useContext, useState } from 'react'

const SAMPLE_LISTINGS = [
  {
    id: 1,
    title: 'PureSound Pro X — Premium Wireless Noise-Cancelling Headphones',
    description:
      'Experience audio like never before with the PureSound Pro X. Engineered for audiophiles and everyday listeners alike, these headphones deliver rich, immersive sound while intelligently silencing the world around you.',
    features: [
      '30-hour battery life with fast-charge (10 min = 3 hrs playback)',
      'Industry-leading active noise cancellation with 3 adjustable levels',
      'Bluetooth 5.3 with multipoint pairing — connect to 2 devices simultaneously',
      'Ultra-soft memory foam ear cushions for all-day comfort',
      'Built-in voice assistant support (Alexa, Google Assistant, Siri)',
    ],
    priceRange: '$149.99 – $179.99',
    targetAudience: 'Audiophiles, remote workers, and commuters aged 25–45',
    keywords: ['wireless headphones', 'noise cancelling', 'bluetooth audio', 'premium sound'],
    date: '2026-04-22',
    costCents: 72,
  },
  {
    id: 2,
    title: 'HydroTrack Smart Water Bottle',
    description:
      "Stay hydrated smarter with HydroTrack. This intelligent 32oz bottle monitors your daily intake, sends reminders via its LED ring, and syncs with your favourite health apps to keep you on track effortlessly.",
    features: [
      "LED hydration reminder ring glows when it's time to drink",
      'Temperature display shows drink temp in Celsius or Fahrenheit',
      'Tracks daily intake with smartphone app sync (iOS & Android)',
      'BPA-free Tritan plastic, dishwasher safe',
      '24-hour cold / 12-hour hot insulation',
    ],
    priceRange: '$39.99 – $49.99',
    targetAudience: 'Health-conscious consumers, gym-goers, and office workers aged 18–40',
    keywords: ['smart water bottle', 'hydration tracker', 'fitness accessories', 'BPA-free'],
    date: '2026-04-21',
    costCents: 54,
  },
]

const AppContext = createContext()

export function AppProvider({ children }) {
  // balance is in cents — same unit as the API (/balance returns cents, frontend divides by 100)
  const [balance, setBalance] = useState(0)
  const [showWelcomeBanner, setShowWelcomeBanner] = useState(true)
  const [autoReload, setAutoReload] = useState({ enabled: false, threshold: 100, reloadCents: 1000 })
  const [listings, setListings] = useState(SAMPLE_LISTINGS)
  const [apiCalls, setApiCalls] = useState([])
  const userName = 'Workshop User'

  function spendBalance(cents) {
    setBalance(c => Math.max(0, c - cents))
  }

  function addBalance(cents) {
    setBalance(c => c + cents)
  }

  function saveListing(listing) {
    setListings(prev => [{ ...listing, id: Date.now() }, ...prev])
  }

  function logApiCall(call) {
    const now = new Date()
    setApiCalls(prev => [
      {
        ...call,
        id: Date.now(),
        time: now.toLocaleTimeString('en-US', {
          hour: '2-digit',
          minute: '2-digit',
          second: '2-digit',
        }),
      },
      ...prev,
    ])
  }

  function clearApiCalls() {
    setApiCalls([])
  }

  return (
    <AppContext.Provider
      value={{
        balance,
        spendBalance,
        addBalance,
        showWelcomeBanner,
        setShowWelcomeBanner,
        autoReload,
        setAutoReload,
        listings,
        saveListing,
        apiCalls,
        logApiCall,
        clearApiCalls,
        userName,
      }}
    >
      {children}
    </AppContext.Provider>
  )
}

export function useApp() {
  return useContext(AppContext)
}
