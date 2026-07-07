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
    default_deposit_amount INTEGER NOT NULL DEFAULT 2000,
    stripe_account_id VARCHAR,
    stripe_onboarded BOOLEAN NOT NULL DEFAULT FALSE,
    stripe_onboarding_complete BOOLEAN NOT NULL DEFAULT FALSE,
    google_calendar_id VARCHAR,
    google_refresh_token TEXT,
    twilio_account_sid TEXT,
    twilio_auth_token TEXT,
    twilio_messaging_service_sid VARCHAR,
    front_office_number VARCHAR,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_stylists_email ON stylists(email);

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
    CONSTRAINT fk_conversations_stylist FOREIGN KEY (stylist_id) REFERENCES stylists(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_conversations_stylist_id ON conversations(stylist_id);
CREATE INDEX IF NOT EXISTS ix_conversations_customer_phone ON conversations(customer_phone);

-- Appointments table
CREATE TABLE IF NOT EXISTS appointments (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    stylist_id UUID NOT NULL,
    conversation_id UUID,
    client_name VARCHAR NOT NULL,
    client_phone VARCHAR NOT NULL,
    client_location VARCHAR,
    client_distance_miles JSONB,
    service_id VARCHAR NOT NULL,
    service_description TEXT,
    start_time TIMESTAMPTZ NOT NULL,
    end_time TIMESTAMPTZ NOT NULL,
    status VARCHAR NOT NULL DEFAULT 'tentative',
    deposit_amount NUMERIC(10, 2),
    deposit_status VARCHAR,
    deposit_method VARCHAR,
    stripe_payment_intent VARCHAR,
    stripe_checkout_session VARCHAR,
    google_event_id VARCHAR,
    reminder_sent_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT fk_appointments_stylist FOREIGN KEY (stylist_id) REFERENCES stylists(id) ON DELETE CASCADE,
    CONSTRAINT fk_appointments_conversation FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE SET NULL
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
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_webhook_logs_webhook_id ON webhook_logs(webhook_id);

-- Row Level Security (RLS) policies
ALTER TABLE stylists ENABLE ROW LEVEL SECURITY;
ALTER TABLE conversations ENABLE ROW LEVEL SECURITY;
ALTER TABLE appointments ENABLE ROW LEVEL SECURITY;
ALTER TABLE webhook_logs ENABLE ROW LEVEL SECURITY;

-- Note: You'll need to add specific RLS policies based on your auth requirements
-- Example: Allow authenticated users to read their own data
-- CREATE POLICY "Users can view own stylist profile" ON stylists
--   FOR SELECT USING (auth.uid()::text = id);
