# OneChair - AI Messaging Receptionist for Hair & Nail Stylists

An automated SMS booking system powered by AI that lets stylists receive appointment requests via text message.

## How it works

1. **Stylist signs up** via the dashboard and completes onboarding (profile, location, services).
2. **Stylist connects integrations** in the dashboard: Twilio (SMS), Stripe (deposits), Google Calendar (optional).
3. **Client texts the stylist's Twilio number** and is guided through booking via SMS.
4. **Client shares their ZIP code** — saved on the conversation and used to calculate distance from the stylist's business location.
5. **Client confirms and pays a deposit** — appointment is created and added to Google Calendar.

## Architecture

```
Client SMS
    │
    ▼
Twilio (inbound webhook → /api/webhooks/sms/{stylist_id})
    │
    ▼
FastAPI backend
    ├── /api/webhooks/sms/{stylist_id}   ← SMS conversation loop
    ├── /api/webhooks/stripe             ← payment confirmations
    ├── /api/stylists/me                 ← profile & location setup
    ├── /api/auth/google/...             ← calendar OAuth
    ├── /api/auth/stripe/...             ← Stripe Connect OAuth
    └── /api/...                         ← dashboard API

    │           │           │
    ▼           ▼           ▼
 Gemini    Google Cal    Supabase
 (AI       API (per      (Postgres +
 Studio)   stylist)      Auth)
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
├── backend/          # FastAPI application with Jinja2 templates
│   ├── app/
│   │   ├── api/      # API endpoints & frontend routes
│   │   ├── core/     # Configuration, security, database
│   │   ├── models/   # SQLAlchemy models
│   │   ├── services/ # Business logic
│   │   ├── templates/ # Jinja2 HTML templates
│   │   ├── static/   # CSS and static assets
│   │   └── webhooks/ # SMS handler
│   └── pyproject.toml
├── infra/docker/     # Docker Compose for local dev
├── supabase_schema.sql
├── .env.example
└── DEPLOYMENT.md
```

## Getting Started

### Prerequisites

- Python 3.11+, Poetry
- Docker (recommended) or local Python environment
- Supabase project (Auth + Postgres)
- Google AI Studio API key (Gemini)
- Google OAuth credentials (Calendar)
- Twilio account
- Stripe Connect platform account

### Local Development

**Option 1: Docker (Recommended)**

1. **Environment**
   ```bash
   cp .env.example .env
   # Fill in Supabase, Stripe, Google, Twilio, and generate keys:
   # python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
   # python -c "import secrets; print(secrets.token_urlsafe(32))"
   ```

2. **Database** — run `supabase_schema.sql` in your Supabase SQL Editor.

3. **Run with Docker**
   ```bash
   docker compose -f infra/docker/docker-compose.yml up --build
   ```
   - Application: http://localhost:8000
   - API docs: http://localhost:8000/docs

**Option 2: Local (without Docker)**

1. **Environment** — same as above

2. **Database** — run `supabase_schema.sql` in your Supabase SQL Editor.

3. **Backend**
   ```bash
   cd backend
   poetry install
   poetry run uvicorn app.main:app --reload --app-dir .
   ```
   - Application: http://localhost:8000
   - API docs: http://localhost:8000/docs

### Stylist setup flow (dashboard)

After sign-up, stylists complete onboarding then configure:

| Setting | Where |
|---------|-------|
| Name, phone, city, business ZIP, services, deposit | Onboarding form |
| Service radius (miles) | Dashboard → Setup → Location |
| Twilio Account SID, Auth Token, phone number | Dashboard → Setup → Twilio |
| Stripe Connect | Dashboard → Setup → Connect Stripe |
| Google Calendar | Dashboard → Setup → Connect Google Calendar |

Each stylist gets a unique SMS webhook URL shown in the dashboard:
`{APP_URL}/api/webhooks/sms/{stylist_id}` — configure this in Twilio.

OAuth redirects go to the frontend (`/auth/google/callback` and `/auth/stripe/callback`).

### Client ZIP code flow (SMS)

During booking, the AI asks for the client's ZIP code. It is stored on `conversations.customer_zip` and used with the stylist's business coordinates to calculate distance. Clients outside the stylist's configured service radius are politely declined.

## Local Testing with Webhooks

```bash
ngrok http 8000
```

Use the ngrok URL for:
- Twilio webhook: `https://<ngrok>/api/webhooks/sms/{stylist_id}`
- Stripe webhook: `https://<ngrok>/api/webhooks/stripe`
- `APP_URL` in `.env`

OAuth redirects go to the frontend (`FRONTEND_URL/auth/google/callback` and `/auth/stripe/callback`).

See [DEPLOYMENT.md](DEPLOYMENT.md) for production deployment.

## Development Phases

- **Phase 0**: Foundation — ✅ Complete
- **Phase 1**: Stylist onboarding & dashboard setup — 🔄 In progress
  - [x] Supabase Auth (sign in, sign up)
  - [x] Stylist profile creation API
  - [x] Dashboard setup UI (location, Twilio, Stripe, Calendar)
  - [x] OAuth callback pages (frontend)
- **Phase 2**: AI Conversation Engine — ✅ Mostly complete
  - [x] Customer ZIP collection & distance check
  - [x] Conversation state machine
  - [x] Gemini fallback responses
  - [ ] Full US ZIP centroid database
- **Phase 3**: Payments & Confirmation — ✅ Complete
- **Phase 4**: Reminders & Policy Enforcement — Pending
- **Phase 5**: Dashboard polish — Pending
- **Phase 6**: QA, Hardening & Launch — Pending

## License

Proprietary
