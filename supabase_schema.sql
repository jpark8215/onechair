-- OneChair Database Schema for Supabase
-- Run this in Supabase SQL Editor to create all tables

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Stylists table
CREATE TABLE IF NOT EXISTS stylists (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR NOT NULL,
    email VARCHAR NOT NULL UNIQUE,
    phone VARCHAR NOT NULL,
    timezone VARCHAR NOT NULL DEFAULT 'America/Chicago',
    location_city VARCHAR NOT NULL,
    location_lat DOUBLE PRECISION,
    location_lng DOUBLE PRECISION,
    services JSONB NOT NULL DEFAULT '[]'::jsonb,
    policies JSONB NOT NULL DEFAULT '{}'::jsonb,
    working_hours JSONB NOT NULL DEFAULT '{}'::jsonb,
    default_deposit_amount INTEGER NOT NULL DEFAULT 2000 CHECK (default_deposit_amount >= 0),
    stripe_account_id VARCHAR,
    stripe_onboarded BOOLEAN NOT NULL DEFAULT FALSE,
    stripe_onboarding_complete BOOLEAN NOT NULL DEFAULT FALSE,
    google_calendar_id VARCHAR,
    google_refresh_token TEXT,
    google_access_token TEXT,
    google_token_expires_at TIMESTAMPTZ,
    twilio_account_sid TEXT,
    twilio_auth_token TEXT,
    twilio_messaging_service_sid VARCHAR,
    front_office_number VARCHAR,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_stylists_email ON stylists(email);

-- Services table (for stylist service offerings)
CREATE TABLE IF NOT EXISTS services (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    stylist_id UUID NOT NULL,
    name VARCHAR NOT NULL,
    description TEXT,
    duration_minutes INTEGER NOT NULL CHECK (duration_minutes > 0),
    price_cents INTEGER NOT NULL CHECK (price_cents >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT fk_services_stylist FOREIGN KEY (stylist_id) REFERENCES stylists(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_services_stylist_id ON services(stylist_id);

-- Conversations table
CREATE TABLE IF NOT EXISTS conversations (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    stylist_id UUID NOT NULL,
    channel VARCHAR NOT NULL DEFAULT 'sms',
    customer_phone VARCHAR NOT NULL,
    customer_zip VARCHAR,
    state VARCHAR NOT NULL DEFAULT 'INIT',
    collected JSONB NOT NULL DEFAULT '{}'::jsonb,
    history JSONB NOT NULL DEFAULT '[]'::jsonb,
    last_message_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT fk_conversations_stylist FOREIGN KEY (stylist_id) REFERENCES stylists(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_conversations_stylist_id ON conversations(stylist_id);
CREATE INDEX IF NOT EXISTS ix_conversations_customer_phone ON conversations(customer_phone);
CREATE INDEX IF NOT EXISTS ix_conversations_last_message_at ON conversations(last_message_at);
CREATE INDEX IF NOT EXISTS ix_conversations_stylist_customer_phone ON conversations(stylist_id, customer_phone);

-- Appointments table
CREATE TABLE IF NOT EXISTS appointments (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    stylist_id UUID NOT NULL,
    conversation_id UUID,
    client_name VARCHAR NOT NULL,
    client_phone VARCHAR NOT NULL,
    client_location VARCHAR,
    client_distance_miles NUMERIC(10, 2),
    service_id UUID NOT NULL,
    service_description TEXT,
    start_time TIMESTAMPTZ NOT NULL,
    end_time TIMESTAMPTZ NOT NULL,
    status VARCHAR NOT NULL DEFAULT 'tentative',
    deposit_amount NUMERIC(10, 2) CHECK (deposit_amount >= 0),
    deposit_status VARCHAR,
    deposit_method VARCHAR,
    stripe_payment_intent VARCHAR,
    stripe_checkout_session VARCHAR,
    google_event_id VARCHAR,
    reminder_sent_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT fk_appointments_stylist FOREIGN KEY (stylist_id) REFERENCES stylists(id) ON DELETE CASCADE,
    CONSTRAINT fk_appointments_conversation FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE SET NULL,
    CONSTRAINT fk_appointments_service FOREIGN KEY (service_id) REFERENCES services(id) ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS ix_appointments_stylist_id ON appointments(stylist_id);
CREATE INDEX IF NOT EXISTS ix_appointments_conversation_id ON appointments(conversation_id);

-- Webhook logs table
CREATE TABLE IF NOT EXISTS webhook_logs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    webhook_type VARCHAR NOT NULL,
    webhook_id VARCHAR NOT NULL UNIQUE,
    processed VARCHAR NOT NULL DEFAULT 'pending',
    error_message TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_webhook_logs_webhook_id ON webhook_logs(webhook_id);

-- Row Level Security (RLS) policies
ALTER TABLE stylists ENABLE ROW LEVEL SECURITY;
ALTER TABLE conversations ENABLE ROW LEVEL SECURITY;
ALTER TABLE appointments ENABLE ROW LEVEL SECURITY;
ALTER TABLE webhook_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE services ENABLE ROW LEVEL SECURITY;

-- Stylists RLS policies
-- Stylists can view and update their own profile
CREATE POLICY "Stylists can view own profile" ON stylists
  FOR SELECT USING (auth.uid()::text = id::text);
CREATE POLICY "Stylists can update own profile" ON stylists
  FOR UPDATE USING (auth.uid()::text = id::text);

-- Services RLS policies
-- Stylists can view and manage their own services
CREATE POLICY "Stylists can view own services" ON services
  FOR SELECT USING (auth.uid()::text = stylist_id::text);
CREATE POLICY "Stylists can insert own services" ON services
  FOR INSERT WITH CHECK (auth.uid()::text = stylist_id::text);
CREATE POLICY "Stylists can update own services" ON services
  FOR UPDATE USING (auth.uid()::text = stylist_id::text);
CREATE POLICY "Stylists can delete own services" ON services
  FOR DELETE USING (auth.uid()::text = stylist_id::text);

-- Conversations RLS policies
-- Stylists can view and manage their own conversations
CREATE POLICY "Stylists can view own conversations" ON conversations
  FOR SELECT USING (auth.uid()::text = stylist_id::text);
CREATE POLICY "Stylists can update own conversations" ON conversations
  FOR UPDATE USING (auth.uid()::text = stylist_id::text);

-- Appointments RLS policies
-- Stylists can view and manage their own appointments
CREATE POLICY "Stylists can view own appointments" ON appointments
  FOR SELECT USING (auth.uid()::text = stylist_id::text);
CREATE POLICY "Stylists can update own appointments" ON appointments
  FOR UPDATE USING (auth.uid()::text = stylist_id::text);

-- Webhook logs RLS policies
-- Platform service role can manage webhook logs
CREATE POLICY "Service role can manage webhook logs" ON webhook_logs
  FOR ALL USING (auth.role() = 'service_role');

-- Auto-update updated_at trigger function
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Create triggers for updated_at on all tables
CREATE TRIGGER update_stylists_updated_at BEFORE UPDATE ON stylists
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_services_updated_at BEFORE UPDATE ON services
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_conversations_updated_at BEFORE UPDATE ON conversations
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_appointments_updated_at BEFORE UPDATE ON appointments
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_webhook_logs_updated_at BEFORE UPDATE ON webhook_logs
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
