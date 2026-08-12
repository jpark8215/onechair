import { BrowserRouter, Routes, Route } from 'react-router-dom'
import Login from './pages/auth/Login'
import Signup from './pages/auth/Signup'
import Dashboard from './pages/dashboard/Dashboard'
import ConversationDetails from './pages/dashboard/ConversationDetails'
import Onboarding from './pages/auth/Onboarding'
import GoogleCallback from './pages/auth/GoogleCallback'
import BookingPage from './pages/booking/BookingPage'
import BookingConfirmPage from './pages/booking/BookingConfirmPage'

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/signup" element={<Signup />} />
        <Route path="/onboarding" element={<Onboarding />} />
        <Route path="/dashboard" element={<Dashboard />} />
        <Route path="/dashboard/conversation/:conversationId" element={<ConversationDetails />} />
        <Route path="/auth/google/callback" element={<GoogleCallback />} />
        <Route path="/book/:slug" element={<BookingPage />} />
        <Route path="/booking/confirm/:token" element={<BookingConfirmPage />} />
        <Route path="/" element={<Login />} />
      </Routes>
    </BrowserRouter>
  )
}

export default App
