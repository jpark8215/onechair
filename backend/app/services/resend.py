"""
Resend email service — placeholder implementation.
When RESEND_API_KEY is set, sends via Resend API.
Without a key, logs the email to stdout (dev/demo mode).
"""
import logging
import httpx
from app.core.config import settings

logger = logging.getLogger(__name__)


class ResendService:
    """Service for sending transactional emails via Resend."""
    
    async def send_email(self, to: str, subject: str, html: str) -> bool:
        """
        Send a transactional email.

        Returns True on success, False on failure (never raises — email is
        best-effort for notifications).
        """
        if not settings.RESEND_API_KEY:
            logger.info(
                "[EMAIL PLACEHOLDER] to=%s subject=%s\n%s",
                to, subject, html
            )
            return True

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.post(
                    "https://api.resend.com/emails",
                    headers={"Authorization": f"Bearer {settings.RESEND_API_KEY}"},
                    json={
                        "from": settings.EMAIL_FROM,
                        "to": [to],
                        "subject": subject,
                        "html": html,
                    },
                )
                resp.raise_for_status()
                return True
        except Exception as e:
            logger.error("Failed to send email to %s: %s", to, e)
            return False
    
    def booking_confirmation_html(
        self,
        client_name: str,
        service: str,
        stylist_name: str,
        start_time: str,
        deposit_amount: float,
    ) -> str:
        return f"""
<p>Hi {client_name},</p>
<p>Your appointment is confirmed!</p>
<ul>
  <li><strong>Service:</strong> {service}</li>
  <li><strong>Stylist:</strong> {stylist_name}</li>
  <li><strong>Date/Time:</strong> {start_time}</li>
  <li><strong>Deposit paid:</strong> ${deposit_amount:.2f}</li>
</ul>
<p>See you soon!</p>
"""

    def tentative_booking_html(
        self,
        client_name: str,
        service: str,
        stylist_name: str,
        start_time: str,
    ) -> str:
        return f"""
<p>Hi {client_name},</p>
<p>Your booking request has been received!</p>
<ul>
  <li><strong>Service:</strong> {service}</li>
  <li><strong>Stylist:</strong> {stylist_name}</li>
  <li><strong>Requested Date/Time:</strong> {start_time}</li>
</ul>
<p>The stylist will contact you to schedule the appointment and arrange the payment.</p>
<p>We'll be in touch soon!</p>
"""

    def booking_conflict_html(
        self,
        client_name: str,
        service: str,
        stylist_name: str,
        start_time: str,
        conflict_reason: str,
    ) -> str:
        return f"""
<p>Hi {client_name},</p>
<p>Unfortunately, there's a scheduling conflict with your booking request.</p>
<ul>
  <li><strong>Service:</strong> {service}</li>
  <li><strong>Stylist:</strong> {stylist_name}</li>
  <li><strong>Requested Date/Time:</strong> {start_time}</li>
  <li><strong>Issue:</strong> {conflict_reason}</li>
</ul>
<p>Your payment has been processed, but the stylist will contact you shortly to reschedule or provide alternative options.</p>
<p>We apologize for the inconvenience and appreciate your understanding.</p>
"""

    def stylist_conflict_alert_html(
        self,
        client_name: str,
        client_email: str,
        client_phone: str,
        service: str,
        start_time: str,
        conflict_reason: str,
    ) -> str:
        return f"""
<p><strong>⚠️ SCHEDULING CONFLICT DETECTED</strong></p>
<p>A booking has a conflict and requires your attention:</p>
<ul>
  <li><strong>Client:</strong> {client_name}</li>
  <li><strong>Email:</strong> {client_email}</li>
  <li><strong>Phone:</strong> {client_phone}</li>
  <li><strong>Service:</strong> {service}</li>
  <li><strong>Requested Date/Time:</strong> {start_time}</li>
  <li><strong>Conflict:</strong> {conflict_reason}</li>
</ul>
<p>The client has paid, but the appointment was NOT added to your calendar due to this conflict.</p>
<p>Please contact the client to reschedule or resolve this conflict.</p>
"""

    def new_booking_alert_html(
        self,
        client_name: str,
        client_email: str,
        client_phone: str,
        service: str,
        start_time: str,
    ) -> str:
        return f"""
<p>You have a new booking!</p>
<ul>
  <li><strong>Client:</strong> {client_name}</li>
  <li><strong>Email:</strong> {client_email}</li>
  <li><strong>Phone:</strong> {client_phone}</li>
  <li><strong>Service:</strong> {service}</li>
  <li><strong>Date/Time:</strong> {start_time}</li>
</ul>
"""


# Global instance
resend_service = ResendService()
