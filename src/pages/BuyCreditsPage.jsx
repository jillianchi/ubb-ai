import TopUpSelector from '../components/TopUpSelector'

export default function BuyCreditsPage() {
  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-gray-900">Top Up Credits</h2>
        <p className="mt-1 text-sm text-gray-500">
          Add credits to keep generating listings.
        </p>
      </div>
      <TopUpSelector />
    </div>
  )
}
