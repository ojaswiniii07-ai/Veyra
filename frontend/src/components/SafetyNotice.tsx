import { AlertTriangle } from 'lucide-react'

interface Props {
  variant?: 'default' | 'compact'
  className?: string
}

export default function SafetyNotice({ variant = 'default', className = '' }: Props) {
  if (variant === 'compact') {
    return (
      <div className={`flex items-start gap-2.5 p-3 rounded-lg bg-mist border border-grey text-xs text-slate-muted leading-relaxed ${className}`}>
        <AlertTriangle className="w-4 h-4 text-coral shrink-0 mt-0.5" />
        <span>AI-assisted candidate observations only — not a confirmed diagnosis. Always consult a qualified healthcare professional.</span>
      </div>
    )
  }

  return (
    <div className={`rounded-xl border border-coral/30 bg-coral/5 p-5 ${className}`}>
      <div className="flex items-start gap-3">
        <div className="w-9 h-9 rounded-lg bg-coral/15 flex items-center justify-center shrink-0 mt-0.5">
          <AlertTriangle className="w-[18px] h-[18px] text-coral-dark" />
        </div>
        <div>
          <h4 className="text-sm font-heading font-semibold text-slate mb-1">Medical Limitation Notice</h4>
          <p className="text-[13px] text-slate-muted leading-relaxed">
            Veyra provides AI-assisted educational information only. It does not provide confirmed diagnoses or replace professional medical assessment. No confidence scores or probabilities are displayed. Always consult a qualified healthcare professional for medical advice, diagnosis and treatment decisions.
          </p>
        </div>
      </div>
    </div>
  )
}
