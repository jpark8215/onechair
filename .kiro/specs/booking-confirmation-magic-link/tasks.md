# Implementation Plan: Booking Confirmation Magic Link

## Overview

Build end-to-end magic-link confirmation for appointments: generate a SHA-256-hashed token on BOOKED transition, email it to the client, and serve a self-service page where the client can view, reschedule, or cancel without a password. Backend is Python/FastAPI; frontend is React/TypeScript.

## Tasks

- [ ] 1. Create the BookingToken SQLAlchemy model
  - Create `backend/app/models/booking_token.py` with the `BookingToken` class:
    - `id` (UUID PK), `token_hash` (VARCHAR 64, unique, indexed), `appointment_id` (UUID FK → appointments.id, indexed), `created_at` (TIMESTAMPTZ), `expires_at` (TIMESTAMPTZ NOT NULL)
  - Import and register the model in `backend/app/models/__init__.py` so `Base.metadata.create_all` picks it up
  - Add the raw SQL for the migration as a comment at the top of the file for reference (matches the design's `CREATE TABLE booking_tokens` block)
  - _Requirements: 1.1, 1.2, 1.3_

- [ ] 2. Implement token_service
  - [ ] 2.1 Create `backend/app/services/token_service.py`
    - Implement `generate_token() → tuple[str, str]` using `secrets.token_urlsafe(32)` and `hashlib.sha256`
    - Implement `create_token(appointment_id, appointment_start_time, db) → tuple[str, BookingToken]`:
      - Invalidate any existing token for the appointment by setting its `expires_at = now`; use `db.flush()`, not `db.commit()`
      - Set `expires_at = appointment_start_time - timedelta(hours=24)`; guard: if `expires_at <= now`, set `expires_at = now`
      - `db.flush()` after adding the new token; caller owns the transaction
    - Implement `resolve_token(plaintext, db) → BookingToken | None`:
      - Hash the plaintext, query for a matching unexpired record; return `None` if not found or expired
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.7, 7.1, 7.2, 7.3, 7.6_
  - [ ]* 2.2 Write unit tests for token_service
    - Test `generate_token` returns a 2-tuple and that hashing the plaintext matches the hash
    - Test `create_token` sets `expires_at` to `start_time - 24h` for a normal appointment
    - Test `create_token` guard: `expires_at = now` when the appointment is less than 24h away
    - Test `create_token` invalidates a pre-existing token for the same appointment
    - Test `resolve_token` returns `None` for an expired token and for a non-existent plaintext
    - _Requirements: 1.2, 1.4, 1.7, 7.1, 7.6_

- [ ] 3. Add email templates to resend.py
  - [ ] 3.1 Update `backend/app/services/resend.py`
    - Add `magic_link: str` parameter to the existing `booking_confirmation_html` signature and render it as a clearly labelled CTA link in the HTML body
    - Add `cancellation_client_html(client_name, service, stylist_name, start_time) → str`
    - Add `cancellation_stylist_html(client_name, service, start_time) → str`
    - Add `reschedule_stylist_html(client_name, service, old_time, new_time) → str`
    - All HTML functions must have matching plain-text equivalents passed as the `text` key (or inline in the HTML comment — match existing pattern in `resend.py`)
    - _Requirements: 2.2, 2.3, 6.2, 6.3, 5.2, 5.3_

- [ ] 4. Implement notification_service
  - [ ] 4.1 Create `backend/app/services/notification_service.py`
    - Implement `send_booking_confirmation(appointment, stylist, magic_link, db) → bool`:
      - Format `start_time` using `stylist.timezone` (use `pytz` or `zoneinfo`)
      - Call `resend.send_email` with the updated `booking_confirmation_html(..., magic_link=magic_link)`; include plain-text body
      - Never raise — catch exceptions, log them, return `True/False`
    - Implement `send_cancellation_emails(appointment, stylist, db) → bool`:
      - Fire two emails in parallel with `asyncio.gather`: one to the client (`cancellation_client_html`), one to the stylist (`cancellation_stylist_html`)
      - Retrieve `client_email` from the appointment's linked conversation
    - Implement `send_reschedule_emails(appointment, stylist, old_time, new_magic_link, db) → bool`:
      - Fire two emails in parallel: updated confirmation to the client (reuse `booking_confirmation_html` with new time + new magic link), alert to the stylist (`reschedule_stylist_html`)
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 5.2, 5.3, 6.2, 6.3_

- [ ] 5. Checkpoint — core services complete
  - Ensure `token_service` and `notification_service` import cleanly; run any existing test suite to confirm no regressions.

- [ ] 6. Implement booking_finalization helper
  - Create `backend/app/services/booking_finalization.py`
  - Implement `finalize_booking(conversation, stylist, db) → Appointment`:
    - Call a private `_get_or_create_appointment(conversation, stylist, db)` that checks for an existing `Appointment` by `conversation_id` before creating a new one (avoids duplicate creation on webhook retry)
    - Call `token_service.create_token(appointment.id, appointment.start_time, db)`
    - `db.commit()` once after both appointment and token are in place
    - Build `magic_link = f"{settings.FRONTEND_URL}/booking/confirm/{plaintext}"`
    - Fire-and-forget: `asyncio.create_task(notification_service.send_booking_confirmation(...))`
    - Return the appointment
  - _Requirements: 1.5, 2.1, 2.5_

- [ ] 7. Wire finalize_booking into chat.py and stripe_webhooks.py
  - [ ] 7.1 Update `backend/app/api/chat.py`
    - In `_handle_confirm`, replace the `conversation.state = "BOOKED"` block on the no-Stripe path with a call to `await finalize_booking(conversation, stylist, db)`
    - Keep the existing Stripe path (`AWAITING_PAYMENT`) unchanged — Stripe webhook handles BOOKED for that path
    - _Requirements: 2.1, 1.6_
  - [ ] 7.2 Update `backend/app/api/stripe_webhooks.py`
    - In `_handle_checkout_completed`, replace the existing `resend.send_email` calls and `conversation.state = "BOOKED"` with `await finalize_booking(conversation, stylist, db)`
    - Remove the now-unused direct `resend` import if it becomes unused after this change
    - _Requirements: 2.1, 1.6_

- [ ] 8. Implement booking_confirm API router
  - [ ] 8.1 Create `backend/app/api/booking_confirm.py` with three endpoints
    - `GET /booking/confirm/{token}`:
      - Call `resolve_token`; return 401 `{"detail": "Link expired or invalid"}` if `None`
      - Load the appointment and its service; return 404 if not found
      - Return `{appointment_id, client_name, service_name, stylist_name, start_time (ISO8601), status, magic_link}`
      - `magic_link` in the response is reconstructed as `f"{settings.FRONTEND_URL}/booking/confirm/{token}"` (the same plaintext token from the URL)
      - _Requirements: 4.1, 4.2, 4.3, 4.4, 7.5, 7.6_
    - `POST /booking/confirm/{token}/cancel`:
      - `resolve_token` → 401 if invalid
      - If `status == "completed"` → 409; if `status == "cancelled"` → 410
      - Set `appointment.status = "cancelled"`, `token.expires_at = now`; `db.commit()` in one transaction
      - Fire-and-forget: `send_cancellation_emails`
      - Return `{"status": "cancelled"}`
      - _Requirements: 6.1, 6.2, 6.3, 6.4, 6.5, 6.6, 6.7, 7.4_
    - `POST /booking/confirm/{token}/reschedule`:
      - Request body: `{"new_start_time": "<ISO8601>"}` validated via Pydantic
      - `resolve_token` → 401 if invalid
      - If `status in ("cancelled", "completed")` → 409
      - Derive `new_end_time = new_start_time + service duration`
      - Update appointment fields; call `token_service.create_token(appointment.id, new_start_time, db)`; `db.commit()`
      - Build new magic link; fire-and-forget `send_reschedule_emails`
      - Return `{"status": "rescheduled", "new_magic_link": "..."}`
      - _Requirements: 5.1, 5.2, 5.3, 5.4, 5.5, 5.6_
  - [ ]* 8.2 Write unit tests for booking_confirm endpoints
    - Test GET returns 401 for expired/unknown token, 404 for missing appointment, 200 with correct payload for valid token
    - Test POST cancel returns 401/409/410 for invalid states, 200 and sets status + expires token on success
    - Test POST reschedule returns 401/409 for invalid states, 200 with new_magic_link on success
    - _Requirements: 4.1, 4.2, 4.3, 6.1, 6.5, 6.6, 6.7, 5.1, 5.4, 5.5_

- [ ] 9. Register booking_confirm router in main.py
  - Add `from app.api.booking_confirm import router as booking_confirm_router` to `backend/app/main.py`
  - Add `app.include_router(booking_confirm_router, tags=["booking_confirm"])` (no `/api` prefix — public, same pattern as `book_router`)
  - _Requirements: 4.4_

- [ ] 10. Checkpoint — backend complete
  - Ensure all imports resolve and the app starts without errors. Run the existing test suite.

- [ ] 11. Implement BookingConfirmPage frontend
  - [ ] 11.1 Create `frontend/src/pages/BookingConfirmPage.tsx`
    - On mount, call `GET /booking/confirm/:token` using the token from `useParams()`
    - Loading state: spinner; error/expired state: error card showing "Link expired or invalid — please contact your stylist directly" (stylist name included if available from a partial response)
    - Appointment summary: service name, stylist name, date/time, status badge
    - Cancel button: calls `POST /booking/confirm/:token/cancel`; on success re-fetches and disables both action buttons
    - Reschedule section: a `<input type="datetime-local" />` date picker; on submit calls `POST /booking/confirm/:token/reschedule`; on success shows the new magic link URL and prompts client to check email
    - Both action buttons are hidden (not just disabled) when `status === "cancelled"` or `status === "completed"`
    - _Requirements: 4.1, 4.2, 4.4, 4.5, 5.1, 6.1_
  - [ ] 11.2 Update `frontend/src/App.tsx`
    - Add `import BookingConfirmPage from './pages/BookingConfirmPage'`
    - Add `<Route path="/booking/confirm/:token" element={<BookingConfirmPage />} />` alongside the existing routes
    - _Requirements: 4.4_

- [ ] 12. Final checkpoint — Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- Tasks marked with `*` are optional and can be skipped for an MVP
- `db.flush()` (not `db.commit()`) is used inside token_service so the caller controls the transaction boundary
- The `resolve_token` API deliberately returns the same 401 for "not found" vs "expired" to prevent timing-based enumeration (Requirement 7.6)
- `client_email` for cancellation/reschedule emails must be fetched from the linked `Conversation` record since `Appointment` has no `client_email` column
- SMS is out of scope per Requirement 3

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1", "3.1"] },
    { "id": 1, "tasks": ["2.1"] },
    { "id": 2, "tasks": ["2.2", "4.1"] },
    { "id": 3, "tasks": ["6"] },
    { "id": 4, "tasks": ["7.1", "7.2", "8.1"] },
    { "id": 5, "tasks": ["8.2", "9"] },
    { "id": 6, "tasks": ["11.1"] },
    { "id": 7, "tasks": ["11.2"] }
  ]
}
```
