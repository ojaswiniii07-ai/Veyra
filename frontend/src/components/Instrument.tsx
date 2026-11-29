import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { ArrowUpRight } from 'lucide-react'

export function Brand() {
  return (
    <Link className="brand" to="/" aria-label="Veyra home">
      <svg width="34" height="34" viewBox="0 0 40 40" fill="none" aria-hidden="true">
        <rect x="1" y="1" width="38" height="38" rx="9" fill="currentColor" />
        <path d="m7 12 9.2 17.5h3.7L33 9.4h-6.5l-8.2 13.2-5.8-10.6z" fill="#102421" />
        <path d="M25 28h8" stroke="#102421" strokeWidth="2.3" />
      </svg>
      <span>
        Veyra<span className="brand-period">.</span>
      </span>
    </Link>
  )
}
export function Kicker({ children, index }: { children: ReactNode; index?: string }) {
  return (
    <p className="kicker">
      {index && (
        <>
          <span className="index">{index}</span>
          <span className="divider" aria-hidden="true">
            /
          </span>
        </>
      )}
      {children}
    </p>
  )
}
export function PageHead({
  code,
  label,
  title,
  description,
}: {
  code: string
  label: string
  title: string
  description: string
}) {
  return (
    <header className="page-head">
      <div className="wrap">
        <Kicker index={code}>{label}</Kicker>
        <h1>{title}</h1>
        <p className="lede">{description}</p>
      </div>
    </header>
  )
}
export function ActionLink({
  to,
  children,
  secondary = false,
}: {
  to: string
  children: ReactNode
  secondary?: boolean
}) {
  return (
    <Link to={to} className={'btn ' + (secondary ? 'btn-secondary' : 'btn-primary')}>
      {children}
      <ArrowUpRight size={17} aria-hidden="true" />
    </Link>
  )
}
