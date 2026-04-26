export default function CreditBalance({ balance }) {
  if (balance === null) return null

  // balance is in cents from the API
  const dollars = (balance / 100).toFixed(2)
  const isLow = balance < 100 // less than $1.00

  return (
    <span
      className={`flex items-center gap-1 text-[13px] font-medium px-2.5 py-1 rounded-full ${
        isLow ? 'bg-red-50 text-red-600' : 'bg-amber-50 text-amber-700'
      }`}
      style={{ border: isLow ? '1px solid #fecaca' : '1px solid #fde68a' }}
    >
      {isLow ? '⚠️' : '💳'} ${dollars}
    </span>
  )
}
