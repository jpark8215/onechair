"""
Twilio service for sending SMS messages.
"""
import httpx
import hmac
import hashlib
import base64
from app.core.config import settings
from app.core.security import decrypt_token
from app.models.stylist import Stylist
from typing import Optional


class TwilioService:
    """Service for sending SMS messages via Twilio."""
    
    def __init__(self):
        self.api_url = "https://api.twilio.com/2010-04-01"
    
    def get_twilio_credentials(self, stylist: Stylist) -> tuple[str, str, Optional[str]]:
        """
        Get Twilio credentials for a stylist.
        
        Args:
            stylist: Stylist model instance
            
        Returns:
            Tuple of (account_sid, auth_token, messaging_service_sid)
        """
        # Use stylist's credentials if available
        if stylist.twilio_account_sid and stylist.twilio_auth_token:
            return (
                decrypt_token(stylist.twilio_account_sid),
                decrypt_token(stylist.twilio_auth_token),
                stylist.twilio_messaging_service_sid
            )
        
        # Fall back to platform defaults
        if settings.TWILIO_ACCOUNT_SID and settings.TWILIO_AUTH_TOKEN:
            return (
                settings.TWILIO_ACCOUNT_SID,
                settings.TWILIO_AUTH_TOKEN,
                settings.TWILIO_MESSAGING_SERVICE_SID
            )
        
        raise ValueError("No Twilio credentials available")
    
    async def send_sms(
        self,
        to_number: str,
        message: str,
        stylist: Stylist,
        from_number: Optional[str] = None
    ) -> dict:
        """
        Send an SMS message via Twilio.
        
        Args:
            to_number: Recipient phone number
            message: Message content
            stylist: Stylist model instance for credentials
            from_number: Optional sender number (uses front_office_number or messaging service)
            
        Returns:
            Twilio response data
        """
        account_sid, auth_token, messaging_service_sid = self.get_twilio_credentials(stylist)
        
        # Determine sender number
        sender = from_number or stylist.front_office_number
        
        async with httpx.AsyncClient() as client:
            if messaging_service_sid:
                # Use messaging service
                response = await client.post(
                    f"{self.api_url}/Accounts/{account_sid}/Messages.json",
                    auth=(account_sid, auth_token),
                    data={
                        "To": to_number,
                        "Body": message,
                        "MessagingServiceSid": messaging_service_sid
                    }
                )
            elif sender:
                # Use specific phone number
                response = await client.post(
                    f"{self.api_url}/Accounts/{account_sid}/Messages.json",
                    auth=(account_sid, auth_token),
                    data={
                        "To": to_number,
                        "From": sender,
                        "Body": message
                    }
                )
            else:
                raise ValueError("No sender number available - need messaging_service_sid or front_office_number")
            
            response.raise_for_status()
            return response.json()

    def verify_webhook_signature(
        self,
        url: str,
        form_data: dict,
        signature: str,
        auth_token: str
    ) -> bool:
        """
        Verify Twilio webhook signature.
        
        Args:
            url: The full URL of the webhook endpoint
            form_data: Dictionary of form data from the request
            signature: The X-Twilio-Signature header value
            auth_token: The Twilio auth token
            
        Returns:
            True if signature is valid, False otherwise
        """
        # Sort form data by key
        sorted_data = sorted(form_data.items())
        
        # Build the data string
        data_string = url
        for key, value in sorted_data:
            data_string += key + value
        
        # Compute HMAC-SHA1
        computed_signature = hmac.new(
            auth_token.encode('utf-8'),
            data_string.encode('utf-8'),
            hashlib.sha1
        ).digest()
        
        # Base64 encode
        computed_signature_b64 = base64.b64encode(computed_signature).decode('utf-8')
        
        # Compare signatures
        return hmac.compare_digest(computed_signature_b64, signature)


# Global instance
twilio_service = TwilioService()
