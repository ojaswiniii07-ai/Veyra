import { Routes, Route, useLocation } from 'react-router-dom'
import { lazy, Suspense, useEffect, useRef } from 'react'
import type { RefObject } from 'react'
import Navbar from './components/Navbar'
import Footer from './components/Footer'
import { ActionLink, PageHead } from './components/Instrument'
import { useLenis, useMotionChoice } from './hooks/useLenis'
const Home = lazy(() => import('./pages/Landing'))
const Research = lazy(() => import('./workspace/ResearchWorkspace'))
const Patient = lazy(() => import('./workspace/PatientGuide'))
const Academy = lazy(() => import('./pages/Academy'))
const Access = lazy(() => import('./pages/SignIn'))
const About = lazy(() => import('./pages/About'))
const titles: Record<string, string> = {
  '/': 'Orthopaedic imaging research',
  '/clinical': 'Research workspace',
  '/academy': 'Academy',
  '/patient': 'Patient guide',
  '/signin': 'Workspace access',
  '/about': 'Research limits & data handling',
}
function RouteEffects({
  scope,
  motion,
}: {
  scope: RefObject<HTMLElement | null>
  motion: boolean
}) {
  const { pathname, hash } = useLocation(),
    previous = useRef<string | undefined>(undefined)
  useLenis(scope, pathname, motion)
  useEffect(() => {
    document.title = (titles[pathname] || 'Page not found') + ' · Veyra'
    const dest = hash ? document.getElementById(hash.slice(1)) : null
    if (dest) {
      dest.focus({ preventScroll: true })
      dest.scrollIntoView({ block: 'start', behavior: 'instant' })
    } else if (previous.current !== undefined && previous.current !== pathname) {
      scope.current?.focus({ preventScroll: true })
      window.scrollTo({ top: 0, behavior: 'instant' })
    }
    previous.current = pathname
  }, [pathname, hash, scope])
  return null
}
function NotFound() {
  return (
    <>
      <PageHead
        code="404"
        label="Wayfinding"
        title="This page isn’t here."
        description="The address may have changed. Your research workspace is still available from the navigation."
      />
      <div className="wrap page-body">
        <ActionLink to="/">Return to overview</ActionLink>
      </div>
    </>
  )
}
export default function App() {
  const scope = useRef<HTMLElement>(null),
    { pathname } = useLocation(),
    pref = useMotionChoice()
  return (
    <div className="shell">
      <a className="skip-link" href="#main-content">
        Skip to content
      </a>
      <Navbar
        key={pathname}
        motion={pref.enabled}
        available={pref.available}
        toggle={pref.toggle}
      />
      <main ref={scope} id="main-content" tabIndex={-1}>
        <Suspense
          fallback={
            <p className="wrap loading-page" role="status">
              Opening page…
            </p>
          }
        >
          <Routes>
            <Route path="/" element={<Home />} />
            <Route path="/clinical" element={<Research />} />
            <Route path="/academy" element={<Academy />} />
            <Route path="/patient" element={<Patient />} />
            <Route path="/signin" element={<Access />} />
            <Route path="/about" element={<About />} />
            <Route path="*" element={<NotFound />} />
          </Routes>
          <RouteEffects scope={scope} motion={pref.enabled} />
        </Suspense>
      </main>
      <Footer />
    </div>
  )
}
