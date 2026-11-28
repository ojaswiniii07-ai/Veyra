import { Link } from 'react-router-dom'
import { Bone, Heart } from 'lucide-react'

export default function Footer() {
  return (
    <footer className="bg-veyra-950 text-gray-400">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-8">
          {/* Brand */}
          <div className="md:col-span-1">
            <Link to="/" className="flex items-center gap-2 mb-4">
              <div className="w-8 h-8 bg-gradient-to-br from-veyra-500 to-teal-400 rounded-lg flex items-center justify-center">
                <Bone className="w-4 h-4 text-white" />
              </div>
              <span className="text-lg font-bold text-white">VEYRA</span>
            </Link>
            <p className="text-sm leading-relaxed">
              AI-powered Orthopaedic Intelligence Platform. Understand your bones. Discover your condition. Explore the science behind recovery.
            </p>
          </div>

          {/* Modules */}
          <div>
            <h4 className="text-white font-semibold text-sm mb-4">Modules</h4>
            <ul className="space-y-2.5 text-sm">
              <li><Link to="/patient" className="hover:text-teal-400 transition-colors">Veyra Patient</Link></li>
              <li><Link to="/academy" className="hover:text-teal-400 transition-colors">Veyra Academy</Link></li>
              <li><Link to="/clinical" className="hover:text-teal-400 transition-colors">Veyra Clinical</Link></li>
            </ul>
          </div>

          {/* Resources */}
          <div>
            <h4 className="text-white font-semibold text-sm mb-4">Resources</h4>
            <ul className="space-y-2.5 text-sm">
              <li><a href="#" className="hover:text-teal-400 transition-colors">Documentation</a></li>
              <li><a href="#" className="hover:text-teal-400 transition-colors">Medical Disclaimer</a></li>
              <li><a href="#" className="hover:text-teal-400 transition-colors">Privacy Policy</a></li>
            </ul>
          </div>

          {/* Team */}
          <div>
            <h4 className="text-white font-semibold text-sm mb-4">Team Infinite Loop</h4>
            <ul className="space-y-2.5 text-sm">
              <li>Ojaswini <span className="text-xs text-gray-500">(Team Lead)</span></li>
              <li>Palak Chandel</li>
              <li>Sanyam Aggarwal</li>
              <li>Adarsh Bhardwaj</li>
            </ul>
          </div>
        </div>

        <div className="mt-10 pt-6 border-t border-gray-800 flex flex-col sm:flex-row items-center justify-between gap-4">
          <p className="text-xs text-gray-500">
            © 2026 Veyra — Voyager Coding Club, KCC ITM. Not a diagnostic tool.
          </p>
          <p className="text-xs text-gray-500 flex items-center gap-1">
            Made with <Heart className="w-3 h-3 text-rose-500 fill-rose-500" /> for 13th Protocol Hackathon
          </p>
        </div>
      </div>
    </footer>
  )
}
