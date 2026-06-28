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
FastAPI on Cloud Run
    ├── /webhooks/sms          ← main conversation loop
    ├── /webhooks/stripe       ← payment confirmations
    ├── /auth/google/callback  ← calendar OAuth
    ├── /auth/stripe/callback  ← Stripe Connect OAuth
    └── /api/...               ← dashboard API

    │           │           │
    ▼           ▼           ▼
 Gemini    Google Cal    Supabase
 (Vertex   API (per      (Postgres +
  AI)      stylist)      storage))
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
│   ├── tests/        # Tests
│   └── pyproject.toml
├── frontend/         # React dashboard
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   └── lib/
│   └── package.json
├── infra/            # Infrastructure configs
│   ├── cloud-run/
│   ├── terraform/    # (optional)
│   └── docker/
└── .env.example      # Environment variables template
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
   alembic upgrade head
   uvicorn app.main:app --reload
   ```

3. **Database**
   ```bash
   # Using Supabase CLI
   supabase start
   ```

## Environment Variables

See `.env.example` for all required variables.

## Development Phases

- **Phase 0**: Foundation (repo, DB, CI, Cloud Run skeleton)
- **Phase 1**: Stylist Onboarding (auth, Google Calendar, Stripe Connect, Twilio)
- **Phase 2**: AI Conversation Engine (SMS loop, Gemini, availability)
- **Phase 3**: Payments & Confirmation (Stripe Checkout, webhook, calendar event)
- **Phase 4**: Reminders & Policy Enforcement (cron job, reschedule/cancel)
- **Phase 5**: Dashboard Polish (appointment list, profile management)
- **Phase 6**: QA, Hardening & Launch

## License

Proprietary
