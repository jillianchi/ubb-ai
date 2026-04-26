import WelcomeBanner from '../components/WelcomeBanner'
import ListingForm from '../components/ListingForm'
import ListingHistory from '../components/ListingHistory'

export default function DashboardPage() {
  return (
    <div className="space-y-8">
      <WelcomeBanner />
      <ListingForm />
      <ListingHistory />
    </div>
  )
}
