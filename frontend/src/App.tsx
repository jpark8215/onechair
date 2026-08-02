import { BrowserRouter, Routes, Route } from 'react-router-dom'
import Login from './pages/auth/Login'
import Dashboard from './pages/dashboard/Dashboard'
import Onboarding from './pages/auth/Onboarding'
import GoogleCallback from './pages/auth/GoogleCallback'
import StripeCallback from './pages/auth/StripeCallback'
import BookingPage from './pages/booking/BookingPage'

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/onboarding" element={<Onboarding />} />
        <Route path="/dashboard" element={<Dashboard />} />
        <Route path="/auth/google/callback" element={<GoogleCallback />} />
        <Route path="/auth/stripe/callback" element={<StripeCallback />} />
        <Route path="/book/:slug" element={<BookingPage />} />
        <Route path="/" element={<Login />} />
      </Routes>
    </BrowserRouter>
  )
}

export default App
