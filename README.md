# OneChair - AI Messaging Receptionist for Hair & Nail Stylists

An automated SMS booking system powered by AI that lets stylists receive appointment requests via text message.

## Architecture

```
Client SMS
    │
    ▼
Twilio (inbound webhook)
    │
    ▼
FastAPI (Hostinger VPS/Shared)
    ├── /webhooks/sms          ← main conversation loop
    ├── /webhooks/stripe       ← payment confirmations
    ├── /auth/google/callback  ← calendar OAuth
    ├── /auth/stripe/callback  ← Stripe Connect OAuth
    └── /api/...               ← dashboard API

    │           │           │
    ▼           ▼           ▼
 Gemini    Google Cal    Supabase
 (Vertex   API (per      (Postgres +
  AI)      stylist)      storage)
                │
                ▼
             Stripe Connect
             (per stylist)
                │
                ▼
           Twilio outbound
```

## Project Structure

```
onechair/
├── backend/          # FastAPI application
│   ├── app/
│   │   ├── api/      # API endpoints
│   │   ├── core/     # Configuration, security
│   │   ├── models/   # Database models
│   │   ├── services/ # Business logic
│   │   └── webhooks/ # Webhook handlers
│   ├── migrations/   # Alembic migrations
│   └── pyproject.toml
├── frontend/         # React dashboard
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   └── lib/
│   └── package.json
├── infra/            # Infrastructure configs
│   └── docker/       # Docker configs for local development
├── .env.example      # Environment variables template
└── DEPLOYMENT.md     # Hostinger deployment guide
```

## Getting Started

### Prerequisites

- Python 3.11+
- Supabase account
- Google Cloud project with Vertex AI enabled
- Twilio account
- Stripe account

### Local Development

1. **Clone and setup environment**
   ```bash
   cp .env.example .env
   # Fill in your environment variables
   ```

2. **Backend setup**
   ```bash
   cd backend
   poetry install
   uvicorn app.main:app --reload
   ```

3. **Frontend (Docker)**
   The frontend is built and served via Docker. No local npm installation required.
   ```bash
   # Build and run with Docker Compose
   docker-compose up --build
   ```

4. **Database**
   ```bash
   # Using Supabase CLI
   supabase start
   ```

## Environment Variables

See `.env.example` for all required variables.

## Local Testing with Webhooks

For local development, use ngrok to test webhooks:

```bash
# Install ngrok from https://ngrok.com/download
ngrok http 8000
```

Use the ngrok URL for:
- `APP_URL` in `.env`
- Twilio webhook URL
- Stripe webhook URL
- Google OAuth redirect URI

See [DEPLOYMENT.md](DEPLOYMENT.md) for production deployment to Hostinger.

## Development Phases

- **Phase 0**: Foundation (repo, DB, migrations) - ✅ Complete
- **Phase 1**: Stylist Onboarding (auth, Google Calendar, Stripe Connect, Twilio) - ✅ Complete
  - [x] Supabase Auth-based authentication (sign in, sign up, session management)
  - [x] Google Calendar OAuth integration (token management, event creation, availability checking)
  - [x] Stripe Connect OAuth for payment processing
  - [x] Twilio SMS service for sending messages
- **Phase 2**: AI Conversation Engine (SMS loop, Gemini, availability) - ✅ Complete
  - [x] ZIP code distance calculation (Haversine + ZIP centroids)
  - [x] Customer ZIP collection in conversation flow
  - [x] Gemini AI integration via Google AI Studio API
  - [x] Conversation state machine (INIT → ZIP → SERVICE → DATETIME → NAME → CONFIRM → PAYMENT → BOOKED)
  - [x] Date/time parsing for natural language input
  - [x] Calendar availability checking integration
  - [x] Twilio webhook endpoint for SMS handling
  - [ ] Load full US ZIP code centroid database (currently using sample data)
- **Phase 3**: Payments & Confirmation (Stripe Checkout, webhook, calendar event) - ✅ Complete
  - [x] Stripe Checkout session creation with platform fee
  - [x] Stripe webhook handler for payment confirmation
  - [x] Appointment creation on payment success
  - [x] Automatic calendar event creation on booking
  - [x] Payment step in conversation flow
  - [x] Configurable deposit amount per stylist
- **Phase 4**: Reminders & Policy Enforcement (cron job, reschedule/cancel) - Pending
- **Phase 5**: Dashboard Polish (appointment list, profile management) - Pending
- **Phase 6**: QA, Hardening & Launch - Pending

## License

Proprietary
