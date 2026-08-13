# OneChair — AI Booking Assistant for Stylists

A conversational web booking system for independent hair and nail stylists. Clients tap a shareable link and book through a chat widget — no app, no SMS friction, no number provisioning.

## How it works

1. **Stylist signs up** and completes onboarding (name, location, services).
2. **OneChair auto-generates** a booking URL (`/book/sarah`) and a bot name (e.g. "Sarah's Snappy Gem").
3. **Stylist shares the link** — Instagram bio, Google Business Profile, QR code, DM, anywhere.
4. **Client opens the link** and chats with the AI assistant to book an appointment.
5. **AI collects**: service → date/time → name → phone → email → confirmation → Stripe deposit.
6. **On payment**: appointment is created, Google Calendar event added, confirmation emails sent to both client and stylist.

## Architecture

```
Client opens /book/sarah
      │
      ▼
React chat widget
      │  POST /book/{slug}/chat  (polling GET /book/{slug}/messages)
      ▼
FastAPI state machine (app/api/chat.py)
      │
      ├── Gemini AI (conversation handling)
      ├── Google Calendar (availability check + event creation)
      ├── Stripe Checkout (deposit link sent in chat)
      └── Resend (email notifications — placeholder if no API key)

Stripe webhook → /api/webhooks/stripe
      │
      ├── Creates Appointment record
      ├── Creates Google Calendar event
      ├── Emails client (confirmation)
      └── Emails stylist (new booking alert)

Background services:
      ├── Calendar sync service (1-minute interval sync)
      └── Calendar webhooks (real-time Google Calendar updates)
```

## Project Structure

```
onechair/
├── backend/
│   └── app/
│       ├── api/
│       │   ├── book.py          ← public booking endpoints (no auth)
│       │   ├── booking_confirm.py ← appointment management via magic links
│       │   ├── chat.py          ← conversation state machine
│       │   ├── stylists.py      ← profile CRUD
│       │   ├── appointments.py  ← appointment management API
│       │   ├── conversations.py ← conversation history
│       │   ├── stripe_webhooks.py ← Stripe payment webhooks
│       │   ├── calendar_webhooks.py ← Google Calendar webhooks
│       │   ├── google_auth.py   ← Google OAuth flow
│       │   ├── stripe_auth.py   ← Stripe Connect integration
│       │   ├── auth.py          ← authentication endpoints
│       │   ├── calendar.py      ← calendar operations
│       │   ├── payments.py      ← payment operations
│       │   ├── frontend.py      ← frontend serving
│       │   └── health.py        ← health check endpoint
│       ├── core/
│       │   ├── config.py
│       │   ├── database.py
│       │   ├── security.py      ← token encryption only
│       │   ├── supabase_auth.py
│       │   └── exceptions.py    ← custom error classes
│       ├── models/
│       │   ├── stylist.py
│       │   ├── conversation.py
│       │   ├── appointment.py
│       │   ├── service.py
│       │   ├── booking_token.py ← magic link tokens
│       │   └── webhook_log.py
│       ├── services/
│       │   ├── gemini.py        ← Gemini AI conversation
│       │   ├── google_calendar.py ← Google Calendar integration
│       │   ├── stripe.py        ← Stripe payments
│       │   ├── resend.py        ← Resend email service
│       │   ├── calendar_sync_service.py ← background calendar sync
│       │   ├── notification_service.py ← email notification orchestration
│       │   ├── token_service.py ← magic link management
│       │   ├── booking_finalization.py ← appointment creation
│       │   └── location.py      ← ZIP geocoding
│       └── utils/
│           ├── oauth.py          ← OAuth utilities
│           ├── decorators.py    ← validation helpers
│           ├── slug.py          ← slug + bot name generation
│           └── datetime_parser.py
├── frontend/
│   └── src/
│       ├── components/
│       │   ├── SetupCard.tsx
│       │   ├── BookingLinkCard.tsx
│       │   ├── SettingsForm.tsx
│       │   └── StripeOnboarding.tsx  ← embedded Stripe onboarding
│       ├── pages/
│       │   ├── booking/
│       │   │   ├── BookingPage.tsx  ← public chat widget
│       │   │   └── BookingConfirmPage.tsx ← appointment management
│       │   ├── dashboard/
│       │   │   ├── Dashboard.tsx ← main dashboard
│       │   │   └── ConversationDetails.tsx ← conversation view
│       │   ├── auth/
│       │   │   ├── Onboarding.tsx
│       │   │   ├── Login.tsx
│       │   │   ├── Signup.tsx
│       │   │   └── GoogleCallback.tsx
│       └── hooks/
│           └── useApi.ts
├── infra/
│   └── docker/
│       ├── docker-compose.yml ← Docker deployment
│       └── Dockerfile
├── supabase_schema.sql
├── .env.example
└── DEPLOYMENT.md
```

## Getting Started

### Prerequisites

- Python 3.11+, Poetry
- Node 18+
- Supabase project
- Google AI Studio API key (Gemini)
- Google OAuth credentials (Calendar)
- Stripe Connect platform account
- Resend API key (optional — emails log to stdout without one)

### Environment variables

```bash
cp .env.example .env
```

Required:
| Variable | Description |
|---|---|
| `ENCRYPTION_KEY` | Fernet key for encrypting tokens at rest |
| `GOOGLE_AI_STUDIO_API_KEY` | Gemini API key |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` / `GOOGLE_REDIRECT_URI` | Google Calendar OAuth |
| `SUPABASE_URL` / `SUPABASE_SERVICE_ROLE_KEY` / `SUPABASE_ANON_KEY` / `DATABASE_URL` | Supabase |
| `STRIPE_CLIENT_ID` / `STRIPE_PLATFORM_SECRET_KEY` / `STRIPE_WEBHOOK_SECRET` | Stripe Connect |

Optional:
| Variable | Description |
|---|---|
| `DEFAULT_TIMEZONE` | Default timezone for new stylists (default: America/Chicago) |
| `RESEND_API_KEY` | Resend API key for email notifications — logs to stdout if absent |
| `EMAIL_FROM` | Sender address (default: `bookings@onechair.app`) |

### Local development

**Backend**
```bash
cd backend
poetry install
poetry run uvicorn app.main:app --reload --app-dir .
```

**Frontend**
```bash
cd frontend
npm install
npm run dev
```

### Database

Run `supabase_schema.sql` in your Supabase SQL Editor.

### Google Calendar OAuth Setup

**One-time platform setup** (stylists connect via UI, no per-stylist configuration needed):

1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. Create a project (or use existing)
3. Enable Calendar API:
   - APIs & Services → Library → search "Google Calendar API" → Enable
4. Create OAuth 2.0 credentials:
   - APIs & Services → Credentials → Create Credentials → OAuth client ID
   - **Data type**: User data
   - **Application type**: Web application
   - **Name**: Any descriptive name (e.g., "OneChair Production")
   - **Authorized redirect URIs**: 
     - `http://localhost:5173/auth/google/callback` (for local dev)
     - Your production URL later (e.g., `https://yourdomain.com/auth/google/callback`)
5. Copy the Client ID and Client Secret
6. Update your `.env` file:
   ```bash
   GOOGLE_CLIENT_ID=your-actual-client-id.apps.googleusercontent.com
   GOOGLE_CLIENT_SECRET=your-actual-client-secret
   GOOGLE_REDIRECT_URI=http://localhost:5173/auth/google/callback
   ```

**How stylists connect** (self-service):
- Stylists click "Connect Google Calendar" in dashboard
- Authorize via standard Google OAuth flow
- Select which calendar to use
- Tokens stored automatically per-stylist

### Stripe Connect Setup

**One-time platform setup** (stylists connect via embedded onboarding, no per-stylist configuration needed):

1. Go to [Stripe Dashboard](https://dashboard.stripe.com)
2. Create a Stripe Connect platform (or use existing)
3. Get your platform credentials:
   - **Client ID**: From Stripe Connect settings
   - **Platform Secret Key**: Your platform's secret key (starts with `sk_live_` or `sk_test_`)
   - **Webhook Secret**: From webhook endpoints in Stripe dashboard
4. Set up webhook endpoint:
   - Create webhook endpoint for `checkout.session.completed` events
   - Point to `https://yourdomain.com/api/webhooks/stripe`
   - Copy the webhook signing secret
5. Update your `.env` file:
   ```bash
   STRIPE_CLIENT_ID=ca_test_... (or ca_live_...)
   STRIPE_PLATFORM_SECRET_KEY=sk_test_... (or sk_live_...)
   STRIPE_WEBHOOK_SECRET=whsec_...
   PLATFORM_FEE_PERCENT=0.10
   ```

**How stylists connect** (self-service):
- Stylists click "Connect Stripe payments" in dashboard
- Complete embedded onboarding flow within your app
- No leaving your site required
- Onboarding handles compliance automatically
- 10% platform fee automatically deducted from deposits

### Demo flow

1. Sign up at `/login`
2. Complete onboarding — profile, location, services
3. Dashboard shows your booking URL: `http://localhost:5173/book/{slug}`
4. Open the booking URL in another tab — chat widget loads instantly
5. Go through the booking flow as a client

No Stripe or Google Calendar required for the demo conversation.

## Booking conversation states

```
INIT → COLLECTING_SERVICE → COLLECTING_DATETIME → COLLECTING_NAME
     → COLLECTING_PHONE → COLLECTING_EMAIL → CONFIRMING
     → AWAITING_PAYMENT → BOOKED
```

## Key Features

### AI-Powered Booking
- Conversational booking flow using Gemini AI (Google Cloud)
- Natural language time parsing (e.g., "tomorrow at 2pm", "next Monday")
- Smart conversation state machine
- Fallback AI responses for out-of-scope queries

### Google Cloud Integration
- **Google AI Studio (Gemini API)**: AI conversation handling and intelligent responses
- **Google Calendar API**: Availability checking, event creation, and real-time sync
- **Google OAuth 2.0**: Secure authentication for calendar access

### Calendar Integration
- Google Calendar OAuth for stylists
- Real-time availability checking
- Automatic event creation on booking
- Background sync service (1-minute interval)
- Calendar webhooks for instant updates
- Event rescheduling detection
- Cancellation sync from calendar

### Payment Processing
- Stripe Connect for payments
- Embedded onboarding for stylists
- Deposit collection during booking
- Platform fee support (configurable percentage)
- Stripe webhook handling

### Email Notifications (Resend)
- Resend email service for transactional emails
- Client confirmation emails after booking
- Stylist notification emails for new bookings
- Cancellation and reschedule notifications
- Tentative booking emails for manual payment cases
- Placeholder templates if Resend API key not configured (logs to stdout)

### Appointment Management
- Dashboard appointment list with status filtering
- Appointment cancellation with 48-hour policy
- Appointment rescheduling with overlap detection
- Magic link tokens for client self-service
- Email notifications for all appointment changes

### Client Features
- Public booking pages via shareable URLs
- No app download required
- Mobile-responsive chat interface
- Payment success pages
- Appointment confirmation via magic links

### Stylist Dashboard
- Setup status tracking
- Profile and services management
- Location and service radius configuration
- Google Calendar connection
- Stripe Connect onboarding
- Conversation history review
- Appointment management

## Onboarding checklist (dashboard)

| Step | Required |
|---|---|
| Name, phone, city, business ZIP, services | ✓ (onboarding form) |
| Bot name | Auto-generated, editable in dashboard |
| Stripe Connect | Required to collect deposits (embedded onboarding) |
| Google Calendar | Optional — enables availability checks |

## Development status

- [x] Web chat widget with polling
- [x] Conversation state machine (service → datetime → name → phone → email → confirm → payment)
- [x] Auto-generated slug + bot name
- [x] Stripe deposit flow with embedded onboarding
- [x] Google Calendar availability + event creation
- [x] Resend email notifications (placeholder templates)
- [x] Background calendar sync service (1-minute interval)
- [x] Google Calendar webhooks for real-time updates
- [x] Calendar picker post-OAuth
- [x] Dashboard appointment management (list, view, cancel, reschedule)
- [x] 48-hour modification policy enforcement
- [x] Appointment overlap detection
- [x] Magic link tokens for appointment management
- [x] Conversation history and details view
- [x] Natural language time parsing
- [x] Multi-timezone support
- [ ] 48-hour reminder emails (cron job)
- [ ] Working hours enforcement
- [x] Code organization and refactoring
- [x] Error handling improvements
- [x] Configurable timezone support

## License

Proprietary
