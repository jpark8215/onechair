# Design Document

## Overview

When a booking transitions to `BOOKED`, the system generates a secure token, stores its SHA-256 hash, and emails the client a magic link at `/booking/confirm/{token}`. Visiting that link lets the client view, reschedule, or cancel their appointment without a password.

All new backend code lives in `backend/app`. The frontend adds one new page and one route entry.

---

## Architecture

### Components

```
chat.py  (existing)
  └─ calls token_service.create_token(appointment_id) on BOOKED transition
  └─ calls notification_service.send_booking_confirmation(...) on BOOKED transition

app/services/token_service.py  (new)
  └─ generate_token() → (plaintext, hash)
  └─ create_token(appointment_id, db) → BookingToken
  └─ resolve_token(plaintext, db) → BookingToken | None

app/services/notification_service.py  (new)
  └─ send_booking_confirmation(appointment, stylist, magic_link, db)
  └─ send_cancellation_emails(appointment, stylist, db)
  └─ send_reschedule_emails(appointment, stylist, old_time, db)

app/models/booking_token.py  (new)
  └─ BookingToken  SQLAlchemy model

app/api/booking_confirm.py  (new)
  └─ GET  /booking/confirm/{token}  → appointment details
  └─ POST /booking/confirm/{token}/cancel
  └─ POST /booking/confirm/{token}/reschedule

frontend/src/pages/BookingConfirmPage.tsx  (new)
frontend/src/App.tsx  (edit — add route)
```

---

## Data Models

### BookingToken

```python
# app/models/booking_token.py

class BookingToken(Base):
    __tablename__ = "booking_tokens"

    id          = Column(UUID, primary_key=True, default=uuid.uuid4)
    token_hash  = Column(String(64), unique=True, nullable=False, index=True)
    appointment_id = Column(UUID, ForeignKey("appointments.id"), nullable=False, index=True)
    created_at  = Column(DateTime(timezone=True), default=datetime.utcnow)
    expires_at  = Column(DateTime(timezone=True), nullable=False)
```

No plaintext token is stored. The `token_hash` is `SHA-256(plaintext_token)` in hex. The unique index on `token_hash` enforces uniqueness and supports fast lookup.

---

## Token Service

```python
# app/services/token_service.py

import secrets, hashlib
from datetime import datetime, timedelta, timezone

TOKEN_TTL_HOURS = None  # expires 24 hours before the appointment start_time

def _hash(plaintext: str) -> str:
    return hashlib.sha256(plaintext.encode()).hexdigest()

def generate_token() -> tuple[str, str]:
    """Returns (plaintext, hash). plaintext is URL-safe base64, 32 bytes entropy."""
    plaintext = secrets.token_urlsafe(32)
    return plaintext, _hash(plaintext)

def create_token(appointment_id, appointment_start_time, db) -> tuple[str, BookingToken]:
    """Invalidate any existing token for this appointment, then create a new one.
    Token expires 24 hours before the appointment start_time."""
    now = datetime.now(timezone.utc)
    existing = db.query(BookingToken).filter_by(appointment_id=appointment_id).first()
    if existing:
        existing.expires_at = now
        db.flush()

    plaintext, token_hash = generate_token()
    expires_at = appointment_start_time - timedelta(hours=24)
    # Guard: if the appointment is less than 24h away, expire immediately (token invalid)
    if expires_at <= now:
        expires_at = now

    token = BookingToken(
        token_hash=token_hash,
        appointment_id=appointment_id,
        expires_at=expires_at,
    )
    db.add(token)
    db.flush()
    return plaintext, token

def resolve_token(plaintext: str, db) -> BookingToken | None:
    """Return a valid, unexpired token record or None."""
    token_hash = _hash(plaintext)
    now = datetime.now(timezone.utc)
    return (
        db.query(BookingToken)
        .filter(
            BookingToken.token_hash == token_hash,
            BookingToken.expires_at > now,
        )
        .first()
    )
```

`create_token` uses `db.flush()` (not `db.commit()`) so the caller controls the transaction boundary. The caller commits once after both token creation and the `BOOKED` state transition.

---

## Notification Service

```python
# app/services/notification_service.py
```

Three async functions, all using the existing `send_email` from `resend.py`. They never raise — errors are logged and the caller gets `True/False`.

### send_booking_confirmation

Sends to the client. HTML body includes: client name, service, stylist name, formatted start time (stylist timezone), deposit amount (if > 0), and the magic link. Plain-text body contains the same fields.

### send_cancellation_emails

Two emails in parallel (`asyncio.gather`):
- Client: cancellation confirmation with appointment summary.
- Stylist: alert with client name, service, original time.

### send_reschedule_emails

Two emails in parallel:
- Client: updated confirmation with new time and a fresh magic link.
- Stylist: alert with client name, service, original time, and new requested time.

---

## API Endpoints

New router: `app/api/booking_confirm.py`. Registered in `main.py` without `/api` prefix (public, like the book router).

### GET /booking/confirm/{token}

Validates token via `token_service.resolve_token`. Returns appointment details.

```
200 { appointment_id, client_name, service_name, stylist_name,
      start_time, status, magic_link }
401 { detail: "Link expired or invalid" }
404 { detail: "Not found" }
```

The frontend uses the `status` field to conditionally render or suppress the reschedule/cancel buttons.

### POST /booking/confirm/{token}/cancel

```
200 { status: "cancelled" }
401  token expired/invalid
409  appointment status is "completed"
410  appointment already cancelled
```

Steps (single transaction):
1. `resolve_token` — 401 if invalid.
2. Check status — 409/410 as above.
3. `appointment.status = "cancelled"`.
4. `token.expires_at = now` (invalidate within same transaction).
5. `db.commit()`.
6. Fire `send_cancellation_emails` (fire-and-forget, does not block response).

### POST /booking/confirm/{token}/reschedule

Request body: `{ "new_start_time": "ISO8601 datetime" }`

```
200 { status: "rescheduled", new_magic_link: "..." }
401  token expired/invalid
409  appointment status is "cancelled" or "completed"
```

Steps (single transaction):
1. `resolve_token` — 401 if invalid.
2. Check status — 409 as above.
3. Derive `end_time` from `new_start_time + service duration`.
4. `appointment.start_time = new_start_time`, `end_time`, `status = "rescheduled"`.
5. `token_service.create_token(appointment_id, db)` → new token (old one invalidated).
6. `db.commit()`.
7. Fire `send_reschedule_emails` with new magic link.
8. Return new magic link in response.

---

## Integration with Existing Chat Flow

In `chat.py`, the two places where `conversation.state = "BOOKED"` is set are:

1. `_handle_confirm` — no-Stripe path (direct confirmation).
2. `api/stripe_webhooks.py` — after payment succeeds.

Both need to run token creation and send the confirmation email. The cleanest approach is a shared helper:

```python
# app/services/booking_finalization.py  (new, small)

async def finalize_booking(conversation, stylist, db):
    """Create appointment record (if not exists), generate token, send email."""
    appointment = _get_or_create_appointment(conversation, stylist, db)
    plaintext, _ = token_service.create_token(appointment.id, db)
    db.commit()
    magic_link = f"{settings.FRONTEND_URL}/booking/confirm/{plaintext}"
    await notification_service.send_booking_confirmation(
        appointment, stylist, magic_link, db
    )
    return appointment
```

Both `chat.py` and `stripe_webhooks.py` call `finalize_booking(...)` at their `BOOKED` transition point.

---

## Frontend

### New route in App.tsx

```tsx
<Route path="/booking/confirm/:token" element={<BookingConfirmPage />} />
```

### BookingConfirmPage.tsx

On mount, calls `GET /booking/confirm/{token}`. Renders:

- Appointment summary (service, stylist, date/time, status).
- **Cancel** button — calls `POST /booking/confirm/{token}/cancel`. On success, refreshes state.
- **Reschedule** button — shows a date/time input, calls `POST /booking/confirm/{token}/reschedule`. On success, updates the displayed magic link URL (or prompts client to check email).
- Both buttons are hidden when `status === "cancelled"` or `status === "completed"`.
- Expired/invalid token: renders an error card with the stylist's name and a "contact stylist" message.

---

## Email Templates

Four templates added to `resend.py`:

| Function | Recipient | Subject |
|---|---|---|
| `booking_confirmation_html(...)` | Client | "Your appointment is confirmed" |
| `cancellation_client_html(...)` | Client | "Your appointment has been cancelled" |
| `cancellation_stylist_html(...)` | Stylist | "Appointment cancelled by client" |
| `reschedule_stylist_html(...)` | Stylist | "Client requested a reschedule" |

The existing `booking_confirmation_html` is updated to accept and render a `magic_link` parameter.

---

## Database Migration

One new table: `booking_tokens`. No changes to existing tables.

```sql
CREATE TABLE booking_tokens (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    token_hash      VARCHAR(64) NOT NULL UNIQUE,
    appointment_id  UUID NOT NULL REFERENCES appointments(id),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at      TIMESTAMPTZ NOT NULL
);
CREATE INDEX ix_booking_tokens_appointment_id ON booking_tokens(appointment_id);
```

The SQLAlchemy model drives table creation via `Base.metadata.create_all` (existing pattern in the project).

---

## Security Notes

- Plaintext token is never stored — only `SHA-256(token)` is in the database.
- `secrets.token_urlsafe(32)` provides 256 bits of entropy.
- Token TTL is 72 hours; cancellation immediately expires the token within the same DB transaction.
- The `resolve_token` lookup path does not distinguish "not found" from "expired" in the API response (both → 401), preventing timing-based enumeration.
- SMS is removed from scope. Confirmation is delivered by email only (via Resend). The magic link itself serves as the no-password access mechanism — clients who lose the email can request a new link via a "resend confirmation" flow (future feature).
