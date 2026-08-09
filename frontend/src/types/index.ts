export type ServiceItem = {
  name: string
  duration_minutes: number
  price_cents?: number
}

export type StylistProfile = {
  id: string
  name: string
  email: string
  phone: string
  timezone: string
  location_city: string
  location_lat: number | null
  location_lng: number | null
  business_zip: string | null
  service_radius_miles: number
  services: ServiceItem[]
  default_deposit_amount: number
  slug: string | null
  bot_name: string | null
  booking_url: string | null
  stripe_onboarded: boolean
  google_calendar_connected: boolean
}

export type Stylist = {
  id: string
  name: string
  email: string
  phone: string
  timezone: string
  location_city: string
  location_lat: number | null
  location_lng: number | null
  services: any[]
  policies: any
  working_hours: any
  default_deposit_amount: number
  stripe_account_id: string | null
  stripe_onboarded: boolean
  google_calendar_id: string | null
  front_office_number: string | null
}

export type Appointment = {
  id: string
  stylist_id: string
  client_name: string
  client_phone: string
  service_description: string
  service_name?: string
  start_time: string
  end_time: string
  status: string
  conflict_reason?: string
  deposit_amount: number
  deposit_status: string
  created_at: string
}

export type SetupStatus = {
  checks: {
    profile_complete: boolean
    location_geocoded: boolean
    services_configured: boolean
    stripe_connected: boolean
    google_calendar_connected: boolean
    ready_for_bookings: boolean
  }
  profile: StylistProfile
}

export type Tab = 'appointments' | 'setup' | 'conversations'

export type Conversation = {
  id: string
  state: string
  client_name: string | null
  client_email: string | null
  client_phone: string | null
  last_message_at: string | null
  created_at: string | null
}
