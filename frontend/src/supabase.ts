import { createClient } from '@supabase/supabase-js'

const supabaseUrl = import.meta.env.VITE_SUPABASE_URL
const supabaseAnonKey = import.meta.env.VITE_SUPABASE_ANON_KEY

export const supabase = createClient(supabaseUrl, supabaseAnonKey)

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
  start_time: string
  end_time: string
  status: string
  deposit_amount: number
  deposit_status: string
  created_at: string
}
