import { useNavigate } from 'react-router-dom'

export default function LoginPage() {
  const navigate = useNavigate()

  return (
    <div className="min-h-screen bg-gray-50 flex items-center justify-center p-4">
      <div className="bg-white border border-gray-200 rounded-2xl p-10 shadow-sm w-full max-w-md text-center space-y-8">
        <div className="space-y-3">
          <div className="text-5xl">🤖</div>
          <h1 className="text-2xl font-bold text-gray-900">ListingBot</h1>
          <p className="text-sm text-gray-500">
            AI-powered product listings, powered by AWS Bedrock
          </p>
        </div>

        <div className="space-y-4 border-t border-gray-100 pt-6">
          {/* TODO: Replace onClick with redirect to real Cognito Hosted UI URL */}
          <button
            onClick={() => navigate('/')}
            className="w-full bg-indigo-600 hover:bg-indigo-700 text-white font-medium px-6 py-3 rounded-lg transition-colors"
          >
            Sign in with Cognito
          </button>

          <div className="flex items-center gap-3 text-gray-300">
            <div className="flex-1 h-px bg-gray-100" />
            <span className="text-xs text-gray-400">powered by</span>
            <div className="flex-1 h-px bg-gray-100" />
          </div>

          <p className="text-xs text-gray-400">Amazon Cognito · AWS Bedrock · Stripe</p>
        </div>
      </div>
    </div>
  )
}
