-- OneChair Database Schema for Supabase
-- Run this in Supabase SQL Editor to create all tables

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- ─── Stylists ────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS stylists (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR NOT NULL,
    email VARCHAR NOT NULL UNIQUE,
    phone VARCHAR NOT NULL,
    timezone VARCHAR NOT NULL,
    location_city VARCHAR NOT NULL,
    location_lat DOUBLE PRECISION,
    location_lng DOUBLE PRECISION,
    services JSONB NOT NULL DEFAULT '[]'::jsonb,
    policies JSONB NOT NULL DEFAULT '{}'::jsonb,
    working_hours JSONB NOT NULL DEFAULT '{}'::jsonb,
    default_deposit_amount INTEGER NOT NULL DEFAULT 2000 CHECK (default_deposit_amount >= 0),
    -- Booking page
    slug VARCHAR UNIQUE,
    bot_name VARCHAR,
    -- Stripe Connect
    stripe_account_id VARCHAR,
    stripe_onboarded BOOLEAN NOT NULL DEFAULT FALSE,
    stripe_onboarding_complete BOOLEAN NOT NULL DEFAULT FALSE,
    -- Google Calendar
    google_calendar_id VARCHAR,
    google_refresh_token TEXT,
    google_access_token TEXT,
    google_token_expires_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_stylists_email ON stylists(email);
CREATE INDEX IF NOT EXISTS ix_stylists_slug ON stylists(slug);

-- ─── Services ─────────────────────────────────────────────────────────────────
-- Note: Services are now stored as JSON in stylists.services column
-- This table is kept for legacy support but can be removed in future migration
CREATE TABLE IF NOT EXISTS services (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    stylist_id UUID NOT NULL,
    name VARCHAR NOT NULL,
    description TEXT,
    duration_minutes INTEGER NOT NULL CHECK (duration_minutes > 0),
    price_cents INTEGER NOT NULL DEFAULT 0 CHECK (price_cents >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT fk_services_stylist FOREIGN KEY (stylist_id) REFERENCES stylists(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_services_stylist_id ON services(stylist_id);

-- ─── Conversations ────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS conversations (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    stylist_id UUID NOT NULL,
    channel VARCHAR NOT NULL DEFAULT 'web',
    client_name VARCHAR,
    client_email VARCHAR,
    client_phone VARCHAR,
    state VARCHAR NOT NULL DEFAULT 'INIT',
    collected JSONB NOT NULL DEFAULT '{}'::jsonb,
    history JSONB NOT NULL DEFAULT '[]'::jsonb,
    last_message_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT fk_conversations_stylist FOREIGN KEY (stylist_id) REFERENCES stylists(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_conversations_stylist_id ON conversations(stylist_id);
CREATE INDEX IF NOT EXISTS ix_conversations_last_message_at ON conversations(last_message_at);

-- ─── Appointments ─────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS appointments (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    stylist_id UUID NOT NULL,
    conversation_id UUID,
    client_name VARCHAR NOT NULL,
    client_phone VARCHAR NOT NULL DEFAULT '',
    client_location VARCHAR,
    client_distance_miles NUMERIC(10, 2),
    service_name VARCHAR,
    service_description TEXT,
    start_time TIMESTAMPTZ NOT NULL,
    end_time TIMESTAMPTZ NOT NULL,
    status VARCHAR NOT NULL DEFAULT 'tentative',
    conflict_reason VARCHAR,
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
    CONSTRAINT fk_appointments_conversation FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS ix_appointments_stylist_id ON appointments(stylist_id);
CREATE INDEX IF NOT EXISTS ix_appointments_conversation_id ON appointments(conversation_id);

-- ─── Booking Tokens ─────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS booking_tokens (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    token_hash VARCHAR(64) NOT NULL UNIQUE,
    appointment_id UUID NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at TIMESTAMPTZ NOT NULL,
    CONSTRAINT fk_booking_tokens_appointment FOREIGN KEY (appointment_id) REFERENCES appointments(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_booking_tokens_token_hash ON booking_tokens(token_hash);
CREATE INDEX IF NOT EXISTS ix_booking_tokens_appointment_id ON booking_tokens(appointment_id);

-- ─── Webhook logs ─────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS webhook_logs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    webhook_type VARCHAR NOT NULL,   -- 'stripe'
    webhook_id VARCHAR NOT NULL UNIQUE,
    processed VARCHAR NOT NULL DEFAULT 'pending',
    error_message TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_webhook_logs_webhook_id ON webhook_logs(webhook_id);

-- ─── Row Level Security ───────────────────────────────────────────────────────
ALTER TABLE stylists ENABLE ROW LEVEL SECURITY;
ALTER TABLE conversations ENABLE ROW LEVEL SECURITY;
ALTER TABLE appointments ENABLE ROW LEVEL SECURITY;
ALTER TABLE webhook_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE services ENABLE ROW LEVEL SECURITY;
ALTER TABLE booking_tokens ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Stylists can view own profile"   ON stylists FOR SELECT USING (auth.uid()::text = id::text);
CREATE POLICY "Stylists can update own profile" ON stylists FOR UPDATE USING (auth.uid()::text = id::text);

CREATE POLICY "Stylists can view own services"   ON services FOR SELECT USING (auth.uid()::text = stylist_id::text);
CREATE POLICY "Stylists can insert own services" ON services FOR INSERT WITH CHECK (auth.uid()::text = stylist_id::text);
CREATE POLICY "Stylists can update own services" ON services FOR UPDATE USING (auth.uid()::text = stylist_id::text);
CREATE POLICY "Stylists can delete own services" ON services FOR DELETE USING (auth.uid()::text = stylist_id::text);

-- Conversations are written by anonymous users (chat widget) via service role
CREATE POLICY "Service role manages conversations" ON conversations FOR ALL USING (auth.role() = 'service_role');
CREATE POLICY "Stylists can view own conversations" ON conversations FOR SELECT USING (auth.uid()::text = stylist_id::text);

CREATE POLICY "Stylists can view own appointments"   ON appointments FOR SELECT USING (auth.uid()::text = stylist_id::text);
CREATE POLICY "Stylists can update own appointments" ON appointments FOR UPDATE USING (auth.uid()::text = stylist_id::text);

CREATE POLICY "Service role can manage webhook logs" ON webhook_logs FOR ALL USING (auth.role() = 'service_role');

-- Booking tokens are managed by the service role (backend system)
CREATE POLICY "Service role can manage booking tokens" ON booking_tokens FOR ALL USING (auth.role() = 'service_role');

-- ─── updated_at trigger ───────────────────────────────────────────────────────
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN NEW.updated_at = NOW(); RETURN NEW; END;
$$ language 'plpgsql';

CREATE TRIGGER update_stylists_updated_at      BEFORE UPDATE ON stylists      FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
CREATE TRIGGER update_services_updated_at      BEFORE UPDATE ON services      FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
CREATE TRIGGER update_conversations_updated_at BEFORE UPDATE ON conversations FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
CREATE TRIGGER update_appointments_updated_at  BEFORE UPDATE ON appointments  FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
CREATE TRIGGER update_webhook_logs_updated_at  BEFORE UPDATE ON webhook_logs  FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
CREATE TRIGGER update_booking_tokens_updated_at BEFORE UPDATE ON booking_tokens FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- ─── Migration for existing databases ───────────────────────────────────────────
-- If you have an existing database, run these ALTER TABLE statements to update:

-- 1. Remove default from stylists.timezone (now required, no default)
-- ALTER TABLE stylists ALTER COLUMN timezone DROP DEFAULT;

-- 2. Replace service_id FK with service_name in appointments
-- ALTER TABLE appointments DROP CONSTRAINT fk_appointments_service;
-- ALTER TABLE appointments DROP COLUMN service_id;
-- ALTER TABLE appointments ADD COLUMN service_name VARCHAR;

-- 3. Update any existing NULL timezone values
-- UPDATE stylists SET timezone = 'America/Chicago' WHERE timezone IS NULL;

-- 4. Add conflict_reason column to appointments (for magic link feature)
-- ALTER TABLE appointments ADD COLUMN conflict_reason VARCHAR;

-- 5. Create booking_tokens table (for magic link feature)
-- CREATE TABLE IF NOT EXISTS booking_tokens (
--     id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
--     token_hash VARCHAR(64) NOT NULL UNIQUE,
--     appointment_id UUID NOT NULL,
--     created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
--     expires_at TIMESTAMPTZ NOT NULL,
--     CONSTRAINT fk_booking_tokens_appointment FOREIGN KEY (appointment_id) REFERENCES appointments(id) ON DELETE CASCADE
-- );
-- CREATE INDEX IF NOT EXISTS ix_booking_tokens_token_hash ON booking_tokens(token_hash);
-- CREATE INDEX IF NOT EXISTS ix_booking_tokens_appointment_id ON booking_tokens(appointment_id);

-- 6. Enable RLS and create policy for booking_tokens
-- ALTER TABLE booking_tokens ENABLE ROW LEVEL SECURITY;
-- CREATE POLICY "Service role can manage booking tokens" ON booking_tokens FOR ALL USING (auth.role() = 'service_role');

-- 7. Add trigger for booking_tokens updated_at
-- CREATE TRIGGER update_booking_tokens_updated_at BEFORE UPDATE ON booking_tokens FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
