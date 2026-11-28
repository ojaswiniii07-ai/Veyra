import { useState, useEffect } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { Menu, X, Bone } from 'lucide-react'

const navLinks = [
  { name: 'Home', path: '/' },
  { name: 'Patient', path: '/patient' },
  { name: 'Academy', path: '/academy' },
  { name: 'Clinical', path: '/clinical' },
]

export default function Navbar() {
  const [mobileOpen, setMobileOpen] = useState(false)
  const [scrolled, setScrolled] = useState(false)
  const location = useLocation()
  const isLanding = location.pathname === '/'

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 40)
    window.addEventListener('scroll', onScroll, { passive: true })
    onScroll()
    return () => window.removeEventListener('scroll', onScroll)
  }, [])

  const isActive = (path: string) => {
    if (path === '/') return location.pathname === '/'
    return location.pathname === path
  }

  // On landing page: transparent on top, glass on scroll. On other pages: always glass.
  const navBg = isLanding && !scrolled
    ? 'bg-transparent'
    : 'glass shadow-sm'

  const textColor = isLanding && !scrolled ? 'text-white/80' : 'text-gray-600'
  const activeText = isLanding && !scrolled ? 'text-white bg-white/15' : 'text-veyra-700 bg-veyra-50'
  const hoverText = isLanding && !scrolled ? 'hover:text-white hover:bg-white/10' : 'hover:text-veyra-700 hover:bg-gray-100'
  const logoText = isLanding && !scrolled ? 'text-white' : 'bg-gradient-to-r from-veyra-700 to-teal-600 bg-clip-text text-transparent'

  return (
    <nav className={`fixed top-0 left-0 right-0 z-50 transition-all duration-300 ${navBg}`}>
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex items-center justify-between h-16">
          {/* Logo */}
          <Link to="/" className="flex items-center gap-2 group">
            <div className="w-9 h-9 bg-gradient-to-br from-veyra-600 to-teal-500 rounded-lg flex items-center justify-center shadow-md group-hover:shadow-lg transition-shadow">
              <Bone className="w-5 h-5 text-white" />
            </div>
            <span className={`text-xl font-bold ${logoText} transition-colors duration-300`}>
              VEYRA
            </span>
          </Link>

          {/* Desktop nav — separate module links */}
          <div className="hidden md:flex items-center gap-1">
            {navLinks.map((link) => (
              <Link
                key={link.path}
                to={link.path}
                className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${
                  isActive(link.path)
                    ? activeText
                    : `${textColor} ${hoverText}`
                }`}
              >
                {link.name}
              </Link>
            ))}
          </div>

          {/* Sign in */}
          <div className="hidden md:flex items-center gap-3">
            <Link
              to="/signin"
              className="px-5 py-2 bg-gradient-to-r from-veyra-600 to-veyra-700 text-white text-sm font-semibold rounded-lg shadow-md hover:shadow-lg hover:from-veyra-700 hover:to-veyra-800 transition-all"
            >
              Sign In
            </Link>
          </div>

          {/* Mobile toggle */}
          <button
            className={`md:hidden p-2 rounded-lg ${textColor} hover:bg-white/10`}
            onClick={() => setMobileOpen(!mobileOpen)}
          >
            {mobileOpen ? <X className="w-6 h-6" /> : <Menu className="w-6 h-6" />}
          </button>
        </div>
      </div>

      {/* Mobile menu */}
      {mobileOpen && (
        <div className="md:hidden border-t border-white/10 glass animate-fade-in">
          <div className="px-4 py-3 space-y-1">
            {navLinks.map((link) => (
              <Link
                key={link.path}
                to={link.path}
                onClick={() => setMobileOpen(false)}
                className={`block px-4 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                  isActive(link.path)
                    ? 'text-veyra-700 bg-veyra-50'
                    : 'text-gray-700 hover:bg-veyra-50 hover:text-veyra-700'
                }`}
              >
                {link.name}
              </Link>
            ))}
            <div className="pt-2 border-t border-gray-200/50">
              <Link
                to="/signin"
                onClick={() => setMobileOpen(false)}
                className="block px-4 py-2.5 text-center bg-gradient-to-r from-veyra-600 to-veyra-700 text-white text-sm font-semibold rounded-lg"
              >
                Sign In
              </Link>
            </div>
          </div>
        </div>
      )}
    </nav>
  )
}
