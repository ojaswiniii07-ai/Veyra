import { useEffect } from 'react'
import { Link } from 'react-router-dom'
import { gsap } from 'gsap'
import {
  Bone,
  Upload,
  Brain,
  FileText,
  BookOpen,
  FlaskConical,
  Stethoscope,
  Shield,
  ArrowRight,
  CheckCircle2,
  Sparkles,
  GraduationCap,
  User,
  Search,
} from 'lucide-react'

export default function Landing() {
  useEffect(() => {
    const ctx = gsap.context(() => {
      const tl = gsap.timeline({ defaults: { ease: 'power3.out' } })
      tl.from('.hero-badge', { y: 20, opacity: 0, duration: 0.6, delay: 0.2 })
        .from('.hero-heading', { y: 40, opacity: 0, duration: 0.8 }, '-=0.3')
        .from('.hero-sub', { y: 30, opacity: 0, duration: 0.7 }, '-=0.4')
        .from('.hero-cta', { y: 20, opacity: 0, duration: 0.5 }, '-=0.3')
        .from('.hero-xray-float', { x: 60, opacity: 0, duration: 1 }, '-=0.6')
    })
    return () => ctx.revert()
  }, [])

  return (
    <div className="overflow-hidden">
      {/* ===== HERO — full-bleed background image ===== */}
      <section className="relative min-h-[92vh] flex items-center overflow-hidden">
        {/* Background image — covers entire hero */}
        <div className="absolute inset-0">
          <img
            src="/hero-xray.jpg"
            alt=""
            className="w-full h-full object-cover"
          />
          {/* Dark overlay so text is readable */}
          <div className="absolute inset-0 bg-gradient-to-r from-veyra-950/95 via-veyra-900/85 to-veyra-900/60" />
          {/* Bottom fade into the gray-50 page background */}
          <div className="absolute bottom-0 left-0 right-0 h-40 bg-gradient-to-t from-gray-50 to-transparent" />
        </div>

        {/* Subtle decorative elements */}
        <div className="absolute inset-0 pointer-events-none">
          <div className="absolute top-20 left-10 w-72 h-72 bg-teal-500/10 rounded-full blur-3xl animate-pulse-slow" />
          <div className="absolute inset-0 opacity-[0.03]" style={{
            backgroundImage: 'linear-gradient(rgba(255,255,255,.1) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,.1) 1px, transparent 1px)',
            backgroundSize: '60px 60px',
          }} />
        </div>

        <div className="relative z-10 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-20 w-full">
          <div className="grid lg:grid-cols-2 gap-12 items-center">
            {/* Left — text content */}
            <div>
              <div className="hero-badge inline-flex items-center gap-2 px-4 py-1.5 rounded-full bg-white/10 border border-white/10 text-teal-300 text-sm mb-8">
                <Sparkles className="w-4 h-4" />
                AI-powered Orthopaedic Intelligence
              </div>

              <h1 className="hero-heading text-5xl sm:text-6xl lg:text-7xl font-bold text-white leading-[1.1] tracking-tight mb-6">
                See beyond<br />
                <span className="bg-gradient-to-r from-teal-400 to-teal-300 bg-clip-text text-transparent">the X-ray.</span>
              </h1>

              <p className="hero-sub text-lg sm:text-xl text-white/70 leading-relaxed max-w-lg mb-10">
                Understand. Learn. Support better care. Veyra brings AI-assisted X-ray intelligence to patients, medical learners, and healthcare professionals.
              </p>

              <div className="hero-cta flex flex-wrap gap-4">
                <Link to="/patient" className="inline-flex items-center gap-2 px-6 py-3 bg-gradient-to-r from-teal-500 to-teal-600 text-white font-semibold rounded-xl shadow-lg hover:shadow-xl hover:from-teal-600 hover:to-teal-700 transition-all">
                  Explore Veyra <ArrowRight className="w-5 h-5" />
                </Link>
                <a href="#how-it-works" className="inline-flex items-center gap-2 px-6 py-3 bg-white/10 text-white font-semibold rounded-xl border border-white/20 hover:bg-white/20 transition-all">
                  How It Works
                </a>
              </div>
            </div>

            {/* Right — floating X-ray card */}
            <div className="hero-xray-float hidden lg:flex justify-center">
              <div className="relative">
                <div className="w-80 h-96 rounded-2xl overflow-hidden border border-white/10 shadow-2xl bg-veyra-950/80 backdrop-blur-sm">
                  <img
                    src="/hero-xray.jpg"
                    alt="X-ray analysis preview"
                    className="w-full h-full object-cover opacity-80"
                  />
                  {/* Analysis overlay */}
                  <div className="absolute inset-0 bg-gradient-to-t from-veyra-950 via-transparent to-transparent" />
                  <div className="absolute bottom-0 left-0 right-0 p-5">
                    <div className="flex items-center gap-2 mb-2">
                      <div className="w-2 h-2 rounded-full bg-teal-400 animate-pulse-slow" />
                      <span className="text-teal-400 text-xs font-semibold tracking-wider uppercase">YOLOv8 · Fracture Localisation</span>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ===== FEATURES GRID ===== */}
      <section className="py-20 bg-gray-50">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="text-center mb-14">
            <h2 className="text-3xl sm:text-4xl font-bold text-gray-900 mb-4">Everything you need for bone health intelligence</h2>
            <p className="text-lg text-gray-500 max-w-2xl mx-auto">From AI-assisted X-ray analysis to medical education, Veyra brings modern technology to orthopaedic understanding.</p>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            <div className="feat-card group bg-white rounded-2xl p-6 shadow-sm border border-gray-100 hover:shadow-lg hover:border-veyra-200 transition-all duration-300">
              <div className="w-12 h-12 rounded-xl bg-veyra-500 flex items-center justify-center text-white mb-4 group-hover:scale-110 transition-transform">
                <Upload className="w-6 h-6" />
              </div>
              <h3 className="text-lg font-semibold text-gray-900 mb-2">X-ray Upload & Analysis</h3>
              <p className="text-sm text-gray-500 leading-relaxed">Upload bone X-rays for AI-assisted fracture detection and localisation using YOLOv8.</p>
            </div>

            <div className="feat-card group bg-white rounded-2xl p-6 shadow-sm border border-gray-100 hover:shadow-lg hover:border-teal-200 transition-all duration-300">
              <div className="w-12 h-12 rounded-xl bg-teal-500 flex items-center justify-center text-white mb-4 group-hover:scale-110 transition-transform">
                <Brain className="w-6 h-6" />
              </div>
              <h3 className="text-lg font-semibold text-gray-900 mb-2">Plain-Language Explanations</h3>
              <p className="text-sm text-gray-500 leading-relaxed">Understand findings in simple, everyday language — no medical jargon required.</p>
            </div>

            <div className="feat-card group bg-white rounded-2xl p-6 shadow-sm border border-gray-100 hover:shadow-lg hover:border-amber-200 transition-all duration-300">
              <div className="w-12 h-12 rounded-xl bg-amber-500 flex items-center justify-center text-white mb-4 group-hover:scale-110 transition-transform">
                <FileText className="w-6 h-6" />
              </div>
              <h3 className="text-lg font-semibold text-gray-900 mb-2">Treatment Education</h3>
              <p className="text-sm text-gray-500 leading-relaxed">Learn about general treatment approaches, recovery and when to seek professional care.</p>
            </div>

            <div className="feat-card group bg-white rounded-2xl p-6 shadow-sm border border-gray-100 hover:shadow-lg hover:border-emerald-200 transition-all duration-300">
              <div className="w-12 h-12 rounded-xl bg-emerald-500 flex items-center justify-center text-white mb-4 group-hover:scale-110 transition-transform">
                <BookOpen className="w-6 h-6" />
              </div>
              <h3 className="text-lg font-semibold text-gray-900 mb-2">Case-Based Learning</h3>
              <p className="text-sm text-gray-500 leading-relaxed">Study fracture patterns, anatomy and radiographic findings through real educational cases.</p>
            </div>

            <div className="feat-card group bg-white rounded-2xl p-6 shadow-sm border border-gray-100 hover:shadow-lg hover:border-rose-200 transition-all duration-300">
              <div className="w-12 h-12 rounded-xl bg-rose-500 flex items-center justify-center text-white mb-4 group-hover:scale-110 transition-transform">
                <FlaskConical className="w-6 h-6" />
              </div>
              <h3 className="text-lg font-semibold text-gray-900 mb-2">Research Assistant</h3>
              <p className="text-sm text-gray-500 leading-relaxed">Search approved medical literature, clinical guidelines and peer-reviewed papers.</p>
            </div>

            <div className="feat-card group bg-white rounded-2xl p-6 shadow-sm border border-gray-100 hover:shadow-lg hover:border-veyra-200 transition-all duration-300">
              <div className="w-12 h-12 rounded-xl bg-veyra-600 flex items-center justify-center text-white mb-4 group-hover:scale-110 transition-transform">
                <Stethoscope className="w-6 h-6" />
              </div>
              <h3 className="text-lg font-semibold text-gray-900 mb-2">Clinical Review Tools</h3>
              <p className="text-sm text-gray-500 leading-relaxed">Professional workspace with AI-assisted analysis, review and editable reports.</p>
            </div>
          </div>
        </div>
      </section>

      {/* ===== HOW IT WORKS ===== */}
      <section id="how-it-works" className="py-20 bg-white">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="text-center mb-14">
            <h2 className="text-3xl sm:text-4xl font-bold text-gray-900 mb-4">How Veyra works</h2>
            <p className="text-lg text-gray-500 max-w-2xl mx-auto">A clear workflow designed to assist — not replace — medical professionals.</p>
          </div>
          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-6">
            {/* Step 01 */}
            <div className="how-step relative">
              <div className="bg-gray-50 rounded-2xl p-6 border border-gray-100 h-full">
                <div className="flex items-center gap-3 mb-4">
                  <span className="text-xs font-bold text-teal-600 bg-teal-50 w-8 h-8 rounded-full flex items-center justify-center">01</span>
                  <div className="w-9 h-9 rounded-lg bg-veyra-50 text-veyra-600 flex items-center justify-center">
                    <Upload className="w-5 h-5" />
                  </div>
                </div>
                <h3 className="font-semibold text-gray-900 mb-2 text-sm">Upload or explore an X-ray</h3>
                <p className="text-gray-500 text-[13px] leading-relaxed">Securely upload a bone X-ray image or browse the educational case library.</p>
              </div>
              <div className="hidden lg:block absolute top-1/2 -right-3 text-gray-300">
                <ArrowRight className="w-4 h-4" />
              </div>
            </div>

            {/* Step 02 */}
            <div className="how-step relative">
              <div className="bg-gray-50 rounded-2xl p-6 border border-gray-100 h-full">
                <div className="flex items-center gap-3 mb-4">
                  <span className="text-xs font-bold text-teal-600 bg-teal-50 w-8 h-8 rounded-full flex items-center justify-center">02</span>
                  <div className="w-9 h-9 rounded-lg bg-veyra-50 text-veyra-600 flex items-center justify-center">
                    <Brain className="w-5 h-5" />
                  </div>
                </div>
                <h3 className="font-semibold text-gray-900 mb-2 text-sm">AI-assisted image analysis</h3>
                <p className="text-gray-500 text-[13px] leading-relaxed">YOLOv8-powered model identifies and localises candidate fracture regions.</p>
              </div>
              <div className="hidden lg:block absolute top-1/2 -right-3 text-gray-300">
                <ArrowRight className="w-4 h-4" />
              </div>
            </div>

            {/* Step 03 */}
            <div className="how-step relative">
              <div className="bg-gray-50 rounded-2xl p-6 border border-gray-100 h-full">
                <div className="flex items-center gap-3 mb-4">
                  <span className="text-xs font-bold text-teal-600 bg-teal-50 w-8 h-8 rounded-full flex items-center justify-center">03</span>
                  <div className="w-9 h-9 rounded-lg bg-veyra-50 text-veyra-600 flex items-center justify-center">
                    <Search className="w-5 h-5" />
                  </div>
                </div>
                <h3 className="font-semibold text-gray-900 mb-2 text-sm">Audience-specific information</h3>
                <p className="text-gray-500 text-[13px] leading-relaxed">Patients get plain language. Students get depth. Clinicians get review tools.</p>
              </div>
              <div className="hidden lg:block absolute top-1/2 -right-3 text-gray-300">
                <ArrowRight className="w-4 h-4" />
              </div>
            </div>

            {/* Step 04 */}
            <div className="how-step">
              <div className="bg-gray-50 rounded-2xl p-6 border border-gray-100 h-full">
                <div className="flex items-center gap-3 mb-4">
                  <span className="text-xs font-bold text-teal-600 bg-teal-50 w-8 h-8 rounded-full flex items-center justify-center">04</span>
                  <div className="w-9 h-9 rounded-lg bg-veyra-50 text-veyra-600 flex items-center justify-center">
                    <Stethoscope className="w-5 h-5" />
                  </div>
                </div>
                <h3 className="font-semibold text-gray-900 mb-2 text-sm">Professional review</h3>
                <p className="text-gray-500 text-[13px] leading-relaxed">Qualified healthcare professionals independently verify or correct AI findings.</p>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ===== THREE MODULES ===== */}
      <section className="py-20 bg-gray-50">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="text-center mb-14">
            <h2 className="text-3xl sm:text-4xl font-bold text-gray-900 mb-4">Three modules. One platform.</h2>
            <p className="text-lg text-gray-500 max-w-2xl mx-auto">Tailored experiences for patients, medical learners and healthcare professionals.</p>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
            {/* Patient */}
            <Link to="/patient" className="mod-card bg-white rounded-2xl p-8 border border-gray-200 hover:shadow-xl hover:border-veyra-300 transition-all duration-300 flex flex-col group">
              <div className="w-14 h-14 rounded-xl bg-veyra-500 flex items-center justify-center text-white mb-6 group-hover:scale-105 transition-transform">
                <User className="w-7 h-7" />
              </div>
              <h3 className="text-xl font-bold text-gray-900 mb-1">Veyra Patient</h3>
              <p className="text-sm font-medium text-veyra-600 mb-4">Understand your X-rays</p>
              <p className="text-sm text-gray-600 leading-relaxed mb-6">Upload X-rays, receive plain-language explanations of possible findings, learn about conditions and get guidance on when to seek professional medical care.</p>
              <ul className="space-y-2.5 mb-8 flex-1">
                <li className="flex items-start gap-2 text-sm text-gray-700"><CheckCircle2 className="w-4 h-4 text-teal-500 mt-0.5 shrink-0" />X-ray upload & AI analysis</li>
                <li className="flex items-start gap-2 text-sm text-gray-700"><CheckCircle2 className="w-4 h-4 text-teal-500 mt-0.5 shrink-0" />Simple-language explanations</li>
                <li className="flex items-start gap-2 text-sm text-gray-700"><CheckCircle2 className="w-4 h-4 text-teal-500 mt-0.5 shrink-0" />Treatment education</li>
                <li className="flex items-start gap-2 text-sm text-gray-700"><CheckCircle2 className="w-4 h-4 text-teal-500 mt-0.5 shrink-0" />Medical consultation guidance</li>
              </ul>
              <div className="inline-flex items-center justify-center gap-2 py-2.5 bg-veyra-500 text-white font-semibold rounded-xl shadow-md group-hover:bg-veyra-600 transition-all text-sm">
                Open Patient <ArrowRight className="w-4 h-4" />
              </div>
            </Link>

            {/* Academy */}
            <Link to="/academy" className="mod-card bg-white rounded-2xl p-8 border border-gray-200 hover:shadow-xl hover:border-teal-300 transition-all duration-300 flex flex-col group">
              <div className="w-14 h-14 rounded-xl bg-teal-500 flex items-center justify-center text-white mb-6 group-hover:scale-105 transition-transform">
                <GraduationCap className="w-7 h-7" />
              </div>
              <h3 className="text-xl font-bold text-gray-900 mb-1">Veyra Academy</h3>
              <p className="text-sm font-medium text-teal-600 mb-4">Learn orthopaedics</p>
              <p className="text-sm text-gray-600 leading-relaxed mb-6">Explore anatomy, study fracture patterns, access medical literature and test your knowledge through quizzes and flashcards.</p>
              <ul className="space-y-2.5 mb-8 flex-1">
                <li className="flex items-start gap-2 text-sm text-gray-700"><CheckCircle2 className="w-4 h-4 text-teal-500 mt-0.5 shrink-0" />Case-based learning</li>
                <li className="flex items-start gap-2 text-sm text-gray-700"><CheckCircle2 className="w-4 h-4 text-teal-500 mt-0.5 shrink-0" />Condition library</li>
                <li className="flex items-start gap-2 text-sm text-gray-700"><CheckCircle2 className="w-4 h-4 text-teal-500 mt-0.5 shrink-0" />Research assistant</li>
                <li className="flex items-start gap-2 text-sm text-gray-700"><CheckCircle2 className="w-4 h-4 text-teal-500 mt-0.5 shrink-0" />Quizzes & flashcards</li>
              </ul>
              <div className="inline-flex items-center justify-center gap-2 py-2.5 bg-teal-500 text-white font-semibold rounded-xl shadow-md group-hover:bg-teal-600 transition-all text-sm">
                Open Academy <ArrowRight className="w-4 h-4" />
              </div>
            </Link>

            {/* Clinical */}
            <Link to="/clinical" className="mod-card bg-white rounded-2xl p-8 border border-gray-200 hover:shadow-xl hover:border-amber-300 transition-all duration-300 flex flex-col group">
              <div className="w-14 h-14 rounded-xl bg-amber-500 flex items-center justify-center text-white mb-6 group-hover:scale-105 transition-transform">
                <Stethoscope className="w-7 h-7" />
              </div>
              <h3 className="text-xl font-bold text-gray-900 mb-1">Veyra Clinical</h3>
              <p className="text-sm font-medium text-amber-600 mb-4">Professional workspace</p>
              <p className="text-sm text-gray-600 leading-relaxed mb-6">AI-assisted X-ray review, candidate finding localisation, literature access and editable professional reports.</p>
              <ul className="space-y-2.5 mb-8 flex-1">
                <li className="flex items-start gap-2 text-sm text-gray-700"><CheckCircle2 className="w-4 h-4 text-teal-500 mt-0.5 shrink-0" />AI-assisted analysis</li>
                <li className="flex items-start gap-2 text-sm text-gray-700"><CheckCircle2 className="w-4 h-4 text-teal-500 mt-0.5 shrink-0" />Finding review & correction</li>
                <li className="flex items-start gap-2 text-sm text-gray-700"><CheckCircle2 className="w-4 h-4 text-teal-500 mt-0.5 shrink-0" />Medical literature access</li>
                <li className="flex items-start gap-2 text-sm text-gray-700"><CheckCircle2 className="w-4 h-4 text-teal-500 mt-0.5 shrink-0" />Report generation</li>
              </ul>
              <div className="inline-flex items-center justify-center gap-2 py-2.5 bg-amber-500 text-white font-semibold rounded-xl shadow-md group-hover:bg-amber-600 transition-all text-sm">
                Open Clinical <ArrowRight className="w-4 h-4" />
              </div>
            </Link>
          </div>
        </div>
      </section>

      {/* ===== SAFETY BANNER ===== */}
      <section className="py-16 bg-veyra-50 border-y border-veyra-100">
        <div className="safety-inner max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 text-center">
          <div className="inline-flex items-center justify-center w-16 h-16 rounded-2xl bg-veyra-600 text-white mb-6">
            <Shield className="w-8 h-8" />
          </div>
          <h2 className="text-2xl sm:text-3xl font-bold text-gray-900 mb-4">Safety is our foundation</h2>
          <p className="text-gray-600 leading-relaxed max-w-2xl mx-auto mb-8">
            Veyra presents candidate findings for review — never confirmed diagnoses. No confidence scores are shown to patients or clinicians. All medical information is evidence-based. Clinicians retain full control over interpretation and treatment decisions.
          </p>
          <div className="flex flex-wrap justify-center gap-4 text-sm">
            <span className="px-4 py-2 bg-white rounded-full border border-veyra-200 text-veyra-700 font-medium shadow-sm">No diagnostic claims</span>
            <span className="px-4 py-2 bg-white rounded-full border border-veyra-200 text-veyra-700 font-medium shadow-sm">No confidence scores</span>
            <span className="px-4 py-2 bg-white rounded-full border border-veyra-200 text-veyra-700 font-medium shadow-sm">Evidence-based information</span>
            <span className="px-4 py-2 bg-white rounded-full border border-veyra-200 text-veyra-700 font-medium shadow-sm">Clinician-controlled</span>
          </div>
        </div>
      </section>

      {/* ===== CTA ===== */}
      <section className="py-20 bg-gradient-to-br from-veyra-900 to-veyra-950 relative overflow-hidden">
        <div className="absolute inset-0 pointer-events-none">
          <div className="absolute top-0 right-0 w-96 h-96 bg-teal-500/10 rounded-full blur-3xl" />
          <div className="absolute bottom-0 left-0 w-96 h-96 bg-veyra-500/10 rounded-full blur-3xl" />
        </div>
        <div className="relative z-10 max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 text-center">
          <Bone className="w-12 h-12 text-teal-400 mx-auto mb-6" />
          <h2 className="text-3xl sm:text-4xl font-bold text-white mb-4">Ready to explore orthopaedic intelligence?</h2>
          <p className="text-veyra-200 text-lg mb-10 max-w-xl mx-auto">
            Whether you're a patient seeking understanding, a student learning orthopaedics, or a clinician reviewing findings — Veyra is here.
          </p>
          <div className="flex flex-wrap justify-center gap-4">
            <Link to="/signin" className="inline-flex items-center gap-2 px-8 py-3.5 bg-gradient-to-r from-teal-500 to-teal-600 text-white font-semibold rounded-xl shadow-lg hover:shadow-xl transition-all">
              Get Started Free <ArrowRight className="w-5 h-5" />
            </Link>
            <Link to="/academy" className="inline-flex items-center gap-2 px-8 py-3.5 bg-white/10 text-white font-semibold rounded-xl border border-white/20 hover:bg-white/20 transition-all">
              Browse Academy
            </Link>
          </div>
        </div>
      </section>
    </div>
  )
}
