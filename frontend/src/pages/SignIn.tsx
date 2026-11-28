import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Bone, Mail, Lock, Eye, EyeOff, ArrowRight, Stethoscope, GraduationCap, User } from 'lucide-react'

type UserRole = 'patient' | 'student' | 'clinician'

const roles: { id: UserRole; label: string; icon: React.ReactNode; desc: string }[] = [
  { id: 'patient', label: 'Patient', icon: <User className="w-5 h-5" />, desc: 'Understand your X-rays' },
  { id: 'student', label: 'Student', icon: <GraduationCap className="w-5 h-5" />, desc: 'Learn orthopaedics' },
  { id: 'clinician', label: 'Clinician', icon: <Stethoscope className="w-5 h-5" />, desc: 'Professional tools' },
]

export default function SignIn() {
  const [isSignUp, setIsSignUp] = useState(false)
  const [showPassword, setShowPassword] = useState(false)
  const [selectedRole, setSelectedRole] = useState<UserRole>('patient')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [name, setName] = useState('')

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    console.log({ email, password, name, role: selectedRole, mode: isSignUp ? 'signup' : 'signin' })
  }

  return (
    <div className="min-h-screen flex">
      {/* Left decorative panel */}
      <div className="hidden lg:flex lg:w-1/2 bg-gradient-to-br from-veyra-800 via-veyra-900 to-veyra-950 relative overflow-hidden">
        <div className="absolute top-20 left-20 w-72 h-72 bg-teal-500/20 rounded-full blur-3xl animate-pulse-slow" />
        <div className="absolute bottom-32 right-16 w-96 h-96 bg-veyra-500/15 rounded-full blur-3xl animate-pulse-slow" style={{ animationDelay: '1.5s' }} />

        <div className="relative z-10 flex flex-col justify-center px-16">
          <Link to="/" className="flex items-center gap-3 mb-12">
            <div className="w-12 h-12 bg-gradient-to-br from-teal-400 to-veyra-400 rounded-xl flex items-center justify-center shadow-lg">
              <Bone className="w-7 h-7 text-white" />
            </div>
            <span className="text-3xl font-bold text-white tracking-tight">VEYRA</span>
          </Link>

          <h1 className="text-4xl font-bold text-white leading-tight mb-4">
            Understand your bones.<br />
            <span className="text-teal-400">Discover your condition.</span>
          </h1>
          <p className="text-veyra-200 text-lg leading-relaxed max-w-md">
            AI-powered orthopaedic intelligence connecting patients, medical learners and healthcare professionals.
          </p>

          <div className="mt-16 grid grid-cols-3 gap-6">
            {[{ n: 'AI Analysis', v: 'YOLOv8' }, { n: 'Modules', v: '3' }, { n: 'Focus', v: 'Safety' }].map((s) => (
              <div key={s.n} className="text-center">
                <div className="text-2xl font-bold text-teal-400">{s.v}</div>
                <div className="text-xs text-veyra-300 mt-1">{s.n}</div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Right form panel */}
      <div className="flex-1 flex items-center justify-center p-6 sm:p-10 bg-gray-50">
        <div className="w-full max-w-md">
          <div className="lg:hidden flex items-center justify-center gap-2 mb-8">
            <div className="w-10 h-10 bg-gradient-to-br from-veyra-600 to-teal-500 rounded-xl flex items-center justify-center">
              <Bone className="w-6 h-6 text-white" />
            </div>
            <span className="text-2xl font-bold bg-gradient-to-r from-veyra-700 to-teal-600 bg-clip-text text-transparent">VEYRA</span>
          </div>

          <div className="text-center mb-8">
            <h2 className="text-2xl font-bold text-gray-900">{isSignUp ? 'Create your account' : 'Welcome back'}</h2>
            <p className="text-gray-500 text-sm mt-2">{isSignUp ? 'Join the orthopaedic intelligence platform' : 'Sign in to continue to Veyra'}</p>
          </div>

          {isSignUp && (
            <div className="mb-6">
              <label className="block text-sm font-medium text-gray-700 mb-2">I am a</label>
              <div className="grid grid-cols-3 gap-2">
                {roles.map((role) => (
                  <button key={role.id} type="button" onClick={() => setSelectedRole(role.id)}
                    className={`flex flex-col items-center gap-1.5 p-3 rounded-xl border-2 transition-all text-sm ${selectedRole === role.id ? 'border-veyra-600 bg-veyra-50 text-veyra-700' : 'border-gray-200 bg-white text-gray-500 hover:border-gray-300'}`}>
                    {role.icon}
                    <span className="font-medium">{role.label}</span>
                  </button>
                ))}
              </div>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            {isSignUp && (
              <div>
                <label htmlFor="name" className="block text-sm font-medium text-gray-700 mb-1">Full name</label>
                <div className="relative">
                  <User className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400" />
                  <input id="name" type="text" value={name} onChange={(e) => setName(e.target.value)} placeholder="Dr. Jane Smith"
                    className="w-full pl-10 pr-4 py-2.5 border border-gray-300 rounded-lg bg-white text-sm focus:outline-none focus:ring-2 focus:ring-veyra-500 focus:border-transparent transition-all" required />
                </div>
              </div>
            )}
            <div>
              <label htmlFor="email" className="block text-sm font-medium text-gray-700 mb-1">Email address</label>
              <div className="relative">
                <Mail className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400" />
                <input id="email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@example.com"
                  className="w-full pl-10 pr-4 py-2.5 border border-gray-300 rounded-lg bg-white text-sm focus:outline-none focus:ring-2 focus:ring-veyra-500 focus:border-transparent transition-all" required />
              </div>
            </div>
            <div>
              <label htmlFor="password" className="block text-sm font-medium text-gray-700 mb-1">Password</label>
              <div className="relative">
                <Lock className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400" />
                <input id="password" type={showPassword ? 'text' : 'password'} value={password} onChange={(e) => setPassword(e.target.value)} placeholder="••••••••"
                  className="w-full pl-10 pr-11 py-2.5 border border-gray-300 rounded-lg bg-white text-sm focus:outline-none focus:ring-2 focus:ring-veyra-500 focus:border-transparent transition-all" required />
                <button type="button" onClick={() => setShowPassword(!showPassword)} className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600">
                  {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
            </div>
            {!isSignUp && (
              <div className="flex items-center justify-between">
                <label className="flex items-center gap-2 text-sm text-gray-600">
                  <input type="checkbox" className="rounded border-gray-300 text-veyra-600 focus:ring-veyra-500" /> Remember me
                </label>
                <a href="#" className="text-sm text-veyra-600 hover:text-veyra-700 font-medium">Forgot password?</a>
              </div>
            )}
            <button type="submit" className="w-full flex items-center justify-center gap-2 py-2.5 bg-gradient-to-r from-veyra-600 to-veyra-700 text-white font-semibold rounded-lg shadow-md hover:shadow-lg hover:from-veyra-700 hover:to-veyra-800 transition-all text-sm">
              {isSignUp ? 'Create Account' : 'Sign In'} <ArrowRight className="w-4 h-4" />
            </button>
          </form>

          <div className="mt-6 text-center text-sm text-gray-500">
            {isSignUp ? 'Already have an account?' : "Don't have an account?"}{' '}
            <button onClick={() => setIsSignUp(!isSignUp)} className="text-veyra-600 font-semibold hover:text-veyra-700">{isSignUp ? 'Sign In' : 'Sign Up'}</button>
          </div>

          <p className="mt-8 text-xs text-center text-gray-400 leading-relaxed">Veyra is an educational and decision-support platform.<br />It is not a substitute for professional medical diagnosis.</p>
          <div className="mt-4 text-center">
            <Link to="/" className="text-xs text-veyra-600 hover:text-veyra-700 font-medium">← Back to home</Link>
          </div>
        </div>
      </div>
    </div>
  )
}
