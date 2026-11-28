import { Routes, Route, useLocation } from 'react-router-dom'
import { useEffect } from 'react'
import Landing from './pages/Landing'
import SignIn from './pages/SignIn'
import Patient from './pages/Patient'
import Academy from './pages/Academy'
import Clinical from './pages/Clinical'
import Navbar from './components/Navbar'
import Footer from './components/Footer'
import useLenis from './hooks/useLenis'

function ScrollToTop() {
  const { pathname } = useLocation()
  useEffect(() => { window.scrollTo(0, 0) }, [pathname])
  return null
}

function MainLayout() {
  const { pathname } = useLocation()
  const isLanding = pathname === '/'

  return (
    <>
      <Navbar />
      <main className={`flex-1 ${isLanding ? '' : 'pt-16'}`}>
        <Routes>
          <Route path="/" element={<Landing />} />
          <Route path="/patient" element={<Patient />} />
          <Route path="/academy" element={<Academy />} />
          <Route path="/clinical" element={<Clinical />} />
        </Routes>
      </main>
      <Footer />
    </>
  )
}

function App() {
  useLenis()

  return (
    <div className="min-h-screen bg-gray-50 flex flex-col">
      <ScrollToTop />
      <Routes>
        <Route path="/signin" element={<SignIn />} />
        <Route path="*" element={<MainLayout />} />
      </Routes>
    </div>
  )
}

export default App
