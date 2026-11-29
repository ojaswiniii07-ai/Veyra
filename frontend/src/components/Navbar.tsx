import { useEffect, useRef, useState } from 'react'
import { NavLink } from 'react-router-dom'
import { Menu, X, Aperture, ArrowUpRight } from 'lucide-react'
import { Brand } from './Instrument'

const paths = [
  ['Overview', '/'],
  ['Research workspace', '/clinical'],
  ['Academy', '/academy'],
  ['Patient guide', '/patient'],
]
type Props = { motion: boolean; available: boolean; toggle: () => void }
export default function Navbar({ motion, available, toggle }: Props) {
  const [open, setOpen] = useState(false),
    trigger = useRef<HTMLButtonElement>(null),
    header = useRef<HTMLElement>(null)
  useEffect(() => {
    if (!open) return
    function key(e: KeyboardEvent) {
      if (e.key === 'Escape') {
        setOpen(false)
        trigger.current?.focus()
      }
    }
    function outside(e: PointerEvent) {
      if (!header.current?.contains(e.target as Node)) setOpen(false)
    }
    const wide = matchMedia('(min-width: 920px)'),
      close = () => {
        if (wide.matches) setOpen(false)
      }
    wide.addEventListener('change', close)
    document.addEventListener('keydown', key)
    document.addEventListener('pointerdown', outside)
    return () => {
      wide.removeEventListener('change', close)
      document.removeEventListener('keydown', key)
      document.removeEventListener('pointerdown', outside)
    }
  }, [open])
  return (
    <header className="site-header" ref={header}>
      <div className="wrap nav-bar">
        <Brand />
        <button
          className="mobile-trigger icon-btn"
          type="button"
          ref={trigger}
          aria-controls="primary-nav"
          aria-expanded={open}
          aria-label={open ? 'Close navigation' : 'Open navigation'}
          onClick={() => setOpen(!open)}
        >
          {open ? <X /> : <Menu />}
        </button>
        <nav
          aria-label="Primary"
          id="primary-nav"
          className={'nav-links' + (open ? ' is-open' : '')}
        >
          {paths.map(([label, to]) => (
            <NavLink key={to} end to={to} onClick={() => setOpen(false)}>
              {label}
            </NavLink>
          ))}
          <div className="nav-actions">
            <button
              className="motion-toggle"
              type="button"
              onClick={toggle}
              disabled={!available}
              aria-pressed={motion}
              title={
                available
                  ? motion
                    ? 'Turn off decorative motion'
                    : 'Turn on decorative motion'
                  : 'Native motion settings for this device'
              }
            >
              <Aperture size={15} aria-hidden="true" /> Motion {motion ? 'on' : 'off'}
            </button>
            <NavLink to="/signin" className="access-link" onClick={() => setOpen(false)}>
              Workspace access <ArrowUpRight size={15} aria-hidden="true" />
            </NavLink>
          </div>
        </nav>
      </div>
    </header>
  )
}
