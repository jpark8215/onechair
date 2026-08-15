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
    
    async def send_email(self, to: str, subject: str, html: str, text: str = None) -> bool:
        """
        Send a transactional email.

        Returns True on success, False on failure (never raises — email is
        best-effort for notifications).
        """
        if not settings.RESEND_API_KEY:
            logger.info(
                "[EMAIL PLACEHOLDER] to=%s subject=%s\n%s\n\n%s",
                to, subject, text or html, html
            )
            return True

        try:
            payload = {
                "from": settings.EMAIL_FROM,
                "to": [to],
                "subject": subject,
                "html": html,
            }
            if text:
                payload["text"] = text
                
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.post(
                    "https://api.resend.com/emails",
                    headers={"Authorization": f"Bearer {settings.RESEND_API_KEY}"},
                    json=payload,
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
        magic_link: str = None,
    ) -> str:
        magic_link_cta = f"<p><a href=\"{magic_link}\" style=\"display: inline-block; background-color: #4F46E5; color: white; padding: 12px 24px; text-decoration: none; border-radius: 6px; font-weight: 500;\">View or Manage Your Appointment</a></p>" if magic_link else ""
        return f"""
<p>Hi {client_name},</p>
<p>Your appointment is confirmed!</p>
<ul>
  <li><strong>Service:</strong> {service}</li>
  <li><strong>Stylist:</strong> {stylist_name}</li>
  <li><strong>Date/Time:</strong> {start_time}</li>
  <li><strong>Deposit paid:</strong> ${deposit_amount:.2f}</li>
</ul>
{magic_link_cta}
<p><strong>Important:</strong> You can reschedule or cancel your appointment up to 48 hours before the scheduled time using the link above.</p>
<p>See you soon!</p>
"""

    def booking_confirmation_text(
        self,
        client_name: str,
        service: str,
        stylist_name: str,
        start_time: str,
        deposit_amount: float,
        magic_link: str = None,
    ) -> str:
        magic_link_text = f"\n\nManage your appointment: {magic_link}" if magic_link else ""
        return f"""
Hi {client_name},

Your appointment is confirmed!

Service: {service}
Stylist: {stylist_name}
Date/Time: {start_time}
Deposit paid: ${deposit_amount:.2f}
{magic_link_text}

Important: You can reschedule or cancel your appointment up to 48 hours before the scheduled time using the link above.

See you soon!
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

    def cancellation_client_html(
        self,
        client_name: str,
        service: str,
        stylist_name: str,
        start_time: str,
        refund_message: str = "",
    ) -> str:
        refund_section = f"<p><strong>Refund Status:</strong> {refund_message}</p>" if refund_message else ""
        return f"""
<p>Hi {client_name},</p>
<p>Your appointment has been cancelled.</p>
<ul>
  <li><strong>Service:</strong> {service}</li>
  <li><strong>Stylist:</strong> {stylist_name}</li>
  <li><strong>Original Date/Time:</strong> {start_time}</li>
</ul>
{refund_section}
<p>If you didn't request this cancellation, please contact {stylist_name} directly.</p>
"""

    def cancellation_client_text(
        self,
        client_name: str,
        service: str,
        stylist_name: str,
        start_time: str,
        refund_message: str = "",
    ) -> str:
        refund_section = f"\nRefund Status: {refund_message}" if refund_message else ""
        return f"""
Hi {client_name},

Your appointment has been cancelled.

Service: {service}
Stylist: {stylist_name}
Original Date/Time: {start_time}
{refund_section}

If you didn't request this cancellation, please contact {stylist_name} directly.
"""

    def cancellation_stylist_html(
        self,
        client_name: str,
        service: str,
        start_time: str,
    ) -> str:
        return f"""
<p><strong>Appointment Cancelled</strong></p>
<p>An appointment has been cancelled by the client:</p>
<ul>
  <li><strong>Client:</strong> {client_name}</li>
  <li><strong>Service:</strong> {service}</li>
  <li><strong>Original Date/Time:</strong> {start_time}</li>
</ul>
"""

    def cancellation_stylist_text(
        self,
        client_name: str,
        service: str,
        start_time: str,
    ) -> str:
        return f"""
Appointment Cancelled

An appointment has been cancelled by the client:

Client: {client_name}
Service: {service}
Original Date/Time: {start_time}
"""

    def reschedule_stylist_html(
        self,
        client_name: str,
        service: str,
        old_time: str,
        new_time: str,
    ) -> str:
        return f"""
<p><strong>Appointment Rescheduled</strong></p>
<p>An appointment has been rescheduled by the client:</p>
<ul>
  <li><strong>Client:</strong> {client_name}</li>
  <li><strong>Service:</strong> {service}</li>
  <li><strong>Original Date/Time:</strong> {old_time}</li>
  <li><strong>New Date/Time:</strong> {new_time}</li>
</ul>
<p>Please update your calendar accordingly.</p>
"""

    def reschedule_stylist_text(
        self,
        client_name: str,
        service: str,
        old_time: str,
        new_time: str,
    ) -> str:
        return f"""
Appointment Rescheduled

An appointment has been rescheduled by the client:

Client: {client_name}
Service: {service}
Original Date/Time: {old_time}
New Date/Time: {new_time}

Please update your calendar accordingly.
"""


# Global instance
resend_service = ResendService()
