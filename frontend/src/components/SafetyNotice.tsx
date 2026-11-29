import { Info } from 'lucide-react'
export default function SafetyNotice() {
  return (
    <p className="safety-note">
      <Info size={17} aria-hidden="true" /> For authorized, de-identified research only. Not for
      diagnosis or patient care.
    </p>
  )
}
