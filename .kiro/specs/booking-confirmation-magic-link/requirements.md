# Requirements Document

## Introduction

After a client completes the booking flow via the OneChair chat bot, they receive a confirmation email containing a magic link. The magic link grants the client passwordless, time-limited access to a self-service page where they can view, reschedule, or cancel their appointment. No client account or password is required. The stylist already has Resend integrated (`resend.py`) for transactional email.

This feature covers:
1. Generating and storing a secure token tied to the appointment.
2. Sending the confirmation email (and optional SMS) with the magic link.
3. Serving the booking confirmation page at `/booking/confirm/{token}`.
4. Allowing the client to reschedule or cancel via that page.
5. Expiring or invalidating tokens appropriately.

## Glossary

- **Magic_Link**: A unique, time-limited URL of the form `/booking/confirm/{token}` that authenticates the client for one appointment without a password.
- **Token**: A cryptographically random, URL-safe string stored server-side and associated with exactly one appointment.
- **Confirmation_Email**: The transactional email sent via Resend after booking is finalised, containing the Magic_Link.
- **Confirmation_Page**: The frontend page rendered when a client visits a Magic_Link.
- **Appointment**: A record in the `appointments` table representing a scheduled service between a client and a stylist.
- **Token_Service**: The backend component responsible for generating, storing, validating, and expiring tokens.
- **Notification_Service**: The backend component responsible for sending confirmation emails (and optional SMS) to the client.
- **Booking_API**: The existing backend component at `/book/{slug}/chat` that drives the chat booking flow.
- **Client**: A guest user (no platform account) who has completed or is managing a booking.
- **Stylist**: A registered platform user who owns the booking page.

---

## Requirements

### Requirement 1: Token Generation and Storage

**User Story:** As a client who just booked an appointment, I want to receive a unique link tied to my booking, so that I can access my appointment details without creating an account.

#### Acceptance Criteria

1. WHEN a booking reaches a confirmed state (conversation state transitions to `BOOKED`), THE Token_Service SHALL generate a cryptographically random, URL-safe base64-encoded token of exactly 32 bytes.
2. WHEN a token is generated, THE Token_Service SHALL store the token alongside the associated `appointment_id`, a `created_at` timestamp, and an `expires_at` timestamp set to 24 hours before the appointment's `start_time`.
3. THE Token_Service SHALL store tokens in a dedicated `booking_tokens` database table such that no two rows may share the same token value.
4. IF a token already exists for an appointment, THEN THE Token_Service SHALL set the previous token's `expires_at` to the current timestamp and issue a new token, such that the previous token is no longer accepted by any endpoint.
5. WHEN a token is generated, THE Token_Service SHALL produce the Magic_Link URL by combining the platform's base URL with the path `/booking/confirm/{token}`.
6. IF token generation or storage fails, THEN THE Token_Service SHALL return an error and the booking SHALL NOT transition to the `BOOKED` state.
7. WHEN a request arrives with a token whose `expires_at` is in the past, THE Token_Service SHALL reject the token and return an HTTP 401 response.

---

### Requirement 2: Confirmation Email

**User Story:** As a client, I want to receive a confirmation email with my appointment details and a magic link, so that I can reference and manage my booking without logging in.

#### Acceptance Criteria

1. WHEN a booking is confirmed (either via Stripe payment webhook or via direct chat confirmation), THE Notification_Service SHALL initiate sending a Confirmation_Email to the client's email address within 30 seconds of the confirmation event.
2. THE Confirmation_Email SHALL include the client's name, service name, stylist's name, appointment date and time (formatted in the stylist's configured timezone), deposit amount (if applicable), and the Magic_Link.
3. THE Confirmation_Email SHALL include a separate plain-text body containing the same information as the HTML body.
4. IF the Resend API returns an error, THEN THE Notification_Service SHALL log the error and return a successful booking response to the caller without blocking on email delivery.
5. WHEN the Notification_Service generates the Confirmation_Email, THE Token_Service SHALL have already produced a valid Magic_Link scoped to the appointment, expiring 24 hours before the appointment's `start_time`.

---

### Requirement 3: ~~Optional SMS Confirmation~~ (Removed from scope)

SMS notifications are out of scope. Confirmation is delivered by email only.

---

### Requirement 4: Confirmation Page — View Appointment

**User Story:** As a client, I want to visit my magic link and see my full appointment details, so that I always have a reference for what I booked.

#### Acceptance Criteria

1. WHEN a Client visits `/booking/confirm/{token}` with a valid, unexpired token, THE Confirmation_Page SHALL display the service name, stylist name, appointment date and time (formatted in the stylist's configured timezone), and appointment status.
2. WHEN a Client visits `/booking/confirm/{token}` with an expired token, THE Confirmation_Page SHALL display a message that includes the stylist's name and states that the link has expired, along with a prompt to contact the stylist directly.
3. WHEN a Client visits `/booking/confirm/{token}` with a token that does not exist, THE Confirmation_Page SHALL display a not-found error page and return an HTTP 404 response.
4. THE Confirmation_Page SHALL be accessible without authentication or cookies.
5. WHEN a Client visits `/booking/confirm/{token}` with a valid token for an appointment whose status is `cancelled`, THE Confirmation_Page SHALL display the cancelled status and suppress the reschedule and cancel action buttons.

---

### Requirement 5: Reschedule via Magic Link

**User Story:** As a client, I want to request a new date and time from my confirmation page, so that I can change my appointment without calling or messaging the stylist.

#### Acceptance Criteria

1. WHEN a Client submits a reschedule request on the Confirmation_Page with a valid token and a new requested date/time that is in the future, THE Booking_API SHALL update the appointment's `start_time`, `end_time`, and `status` to `rescheduled` and commit the change.
2. WHEN a reschedule is committed, THE Notification_Service SHALL send an updated Confirmation_Email to the client containing the new appointment date/time, service name, stylist name, and a new Magic_Link.
3. WHEN a reschedule is committed, THE Notification_Service SHALL send an alert email to the stylist containing the client name, original time, new requested time, and service name.
4. IF the appointment status is `cancelled` or `completed`, THEN THE Booking_API SHALL reject the reschedule request and return an HTTP 409 response.
5. IF a reschedule request is submitted with an expired token, THEN THE Booking_API SHALL return an HTTP 401 response.
6. IF a reschedule request is submitted with a token that does not match any stored record, THEN THE Booking_API SHALL return an HTTP 401 response.

---

### Requirement 6: Cancel via Magic Link

**User Story:** As a client, I want to cancel my appointment from my confirmation page, so that I can free the time slot without needing to contact the stylist manually.

#### Acceptance Criteria

1. WHEN a Client submits a cancellation request on the Confirmation_Page with a valid token, THE Booking_API SHALL update the appointment `status` to `cancelled` and commit the change.
2. WHEN a cancellation is committed, THE Notification_Service SHALL send a cancellation confirmation email to the client containing the client name, service name, stylist name, and original appointment date/time.
3. WHEN a cancellation is committed, THE Notification_Service SHALL send a cancellation alert email to the stylist containing the client name, service name, and original appointment date/time.
4. WHEN a cancellation is committed, THE Token_Service SHALL set the token's `expires_at` to the current timestamp within the same database transaction as the status update, so that the token is no longer accepted by any endpoint.
5. IF a cancellation request is submitted with an expired token, THEN THE Booking_API SHALL return an HTTP 401 response.
6. IF the appointment status is already `cancelled`, THEN THE Booking_API SHALL return an HTTP 410 response.
7. IF the appointment status is `completed`, THEN THE Booking_API SHALL return an HTTP 409 response.

---

### Requirement 7: Token Expiry and Security

**User Story:** As a stylist, I want magic links to expire automatically, so that stale links from old emails cannot be used to modify appointments.

#### Acceptance Criteria

1. WHEN a token's `expires_at` timestamp is before the current UTC time, THE Token_Service SHALL treat the token as invalid for all operations.
2. THE Token_Service SHALL generate tokens using a cryptographically secure random source with at least 256 bits of entropy.
3. THE Token_Service SHALL store token values as a SHA-256 hash in the database, with only the plaintext token transmitted in the Magic_Link.
4. WHEN a token is used to complete a cancellation, THE Token_Service SHALL set the token's `expires_at` to the current UTC time within the same transaction, making it immediately invalid.
5. IF a request arrives with a token whose hash matches a stored record AND whose `expires_at` is after the current UTC time AND whose associated appointment status is `cancelled`, THEN THE Booking_API SHALL return an HTTP 410 (Gone) response.
6. IF a request arrives with a token that either does not match any stored hash or whose `expires_at` is before the current UTC time, THEN THE Booking_API SHALL return an HTTP 401 response without distinguishing between the two cases.
