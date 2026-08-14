"""
Google Calendar OAuth service for calendar integration.

This service handles OAuth token management for Google Calendar API,
including token refresh, event creation, and availability checking.
"""
import httpx
import logging
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from app.core.security import encrypt_token, decrypt_token
from app.core.config import settings
from app.utils import exchange_oauth_code
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)


class GoogleCalendarOAuthService:
    """Service for managing Google Calendar OAuth tokens and API calls."""
    
    def __init__(self):
        self.token_url = "https://oauth2.googleapis.com/token"
        self.calendar_api_base = "https://www.googleapis.com/calendar/v3"
    
    async def exchange_code_for_tokens(self, code: str) -> Dict[str, Any]:
        """
        Exchange OAuth authorization code for access and refresh tokens.

        Args:
            code: OAuth authorization code from Google

        Returns:
            Dict with access_token, refresh_token, expires_in

        Raises:
            ValueError: If token exchange fails
        """
        try:
            return await exchange_oauth_code(
                token_endpoint=self.token_url,
                code=code,
                client_id=settings.GOOGLE_CLIENT_ID,
                client_secret=settings.GOOGLE_CLIENT_SECRET,
                redirect_uri=settings.GOOGLE_REDIRECT_URI
            )
        except Exception as e:
            logger.error(f"Google OAuth token exchange failed: {e}")
            raise ValueError(f"Failed to exchange OAuth code: {str(e)}")
    
    async def refresh_access_token(self, refresh_token: str) -> Dict[str, Any]:
        """
        Refresh an expired access token using the refresh token.

        Args:
            refresh_token: Encrypted or plain refresh token

        Returns:
            Dict with access_token, expires_in (and new refresh_token if provided)

        Raises:
            ValueError: If token refresh fails
        """
        # Decrypt if encrypted
        try:
            decrypted_token = decrypt_token(refresh_token)
        except Exception:
            decrypted_token = refresh_token

        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    self.token_url,
                    data={
                        "refresh_token": decrypted_token,
                        "client_id": settings.GOOGLE_CLIENT_ID,
                        "client_secret": settings.GOOGLE_CLIENT_SECRET,
                        "grant_type": "refresh_token"
                    }
                )
                response.raise_for_status()
                return response.json()
        except httpx.HTTPStatusError as e:
            logger.error(f"Google OAuth token refresh failed: {e}")
            raise ValueError(f"Failed to refresh access token: {e.response.status_code}")
        except Exception as e:
            logger.error(f"Unexpected error during token refresh: {e}")
            raise ValueError("An unexpected error occurred during token refresh")
    
    async def get_valid_access_token(self, stylist: Any, db: Session) -> str:
        """
        Get a valid access token for a stylist, refreshing if necessary.
        
        Args:
            stylist: Stylist model instance
            db: Database session for updating tokens
            
        Returns:
            Valid access token
            
        Raises:
            ValueError: If stylist has not connected Google Calendar
        """
        if not stylist.google_refresh_token:
            raise ValueError("Stylist has not connected Google Calendar")
        
        # Check if access token exists and is still valid (with 5 minute buffer)
        from datetime import datetime, timedelta, timezone
        now = datetime.now(timezone.utc)
        
        if stylist.google_access_token and stylist.google_token_expires_at:
            # Ensure both are timezone-aware for comparison
            expires_at = stylist.google_token_expires_at
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=timezone.utc)
            
            # If token expires in more than 5 minutes, use it
            if expires_at > now + timedelta(minutes=5):
                return decrypt_token(stylist.google_access_token)
        
        # Need to refresh the token
        refresh_token = decrypt_token(stylist.google_refresh_token)
        token_data = await self.refresh_access_token(refresh_token)
        
        # Update stylist with new tokens
        from app.core.security import encrypt_token
        stylist.google_access_token = encrypt_token(token_data.get("access_token"))
        stylist.google_token_expires_at = now + timedelta(seconds=token_data.get("expires_in", 3600))
        
        # If a new refresh token was provided, update it
        if "refresh_token" in token_data:
            stylist.google_refresh_token = encrypt_token(token_data["refresh_token"])
        
        db.commit()
        
        return decrypt_token(stylist.google_access_token)
    
    async def create_calendar_event(
        self,
        access_token: str,
        calendar_id: str,
        summary: str,
        description: str,
        start_time: datetime,
        end_time: datetime,
        attendee_email: Optional[str] = None,
        appointment_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Create an event in Google Calendar.

        Args:
            access_token: Valid OAuth access token
            calendar_id: Google Calendar ID
            summary: Event title
            description: Event description
            start_time: Event start time (datetime object)
            end_time: Event end time (datetime object)
            attendee_email: Optional attendee email

        Returns:
            Created event data from Google Calendar API

        Raises:
            ValueError: If event creation fails
        """
        event_data = {
            "summary": summary,
            "description": description,
            "start": {
                "dateTime": start_time.isoformat(),
                "timeZone": "UTC"
            },
            "end": {
                "dateTime": end_time.isoformat(),
                "timeZone": "UTC"
            },
            "extendedProperties": {
                "private": {
                    "onechair_appointment": "true",
                    "appointment_id": appointment_id or ""
                }
            }
        }

        if attendee_email:
            event_data["attendees"] = [{"email": attendee_email}]

        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{self.calendar_api_base}/calendars/{calendar_id}/events",
                    headers={
                        "Authorization": f"Bearer {access_token}",
                        "Content-Type": "application/json"
                    },
                    json=event_data
                )
                response.raise_for_status()
                return response.json()
        except httpx.HTTPStatusError as e:
            logger.error(f"Google Calendar event creation failed: {e}")
            raise ValueError(f"Failed to create calendar event: {e.response.status_code}")
        except Exception as e:
            logger.error(f"Unexpected error creating calendar event: {e}")
            raise ValueError("An unexpected error occurred while creating the calendar event")

    async def update_calendar_event(
        self,
        access_token: str,
        calendar_id: str,
        event_id: str,
        summary: str,
        description: str,
        start_time: datetime,
        end_time: datetime,
        attendee_email: Optional[str] = None,
        appointment_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Update an existing event in Google Calendar.

        Args:
            access_token: Valid OAuth access token
            calendar_id: Google Calendar ID
            event_id: Google Calendar event ID to update
            summary: Event title
            description: Event description
            start_time: Event start time (datetime object)
            end_time: Event end time (datetime object)
            attendee_email: Optional attendee email
            appointment_id: Optional appointment ID for tracking

        Returns:
            Updated event data from Google Calendar API

        Raises:
            ValueError: If event update fails
        """
        event_data = {
            "summary": summary,
            "description": description,
            "start": {
                "dateTime": start_time.isoformat(),
                "timeZone": "UTC"
            },
            "end": {
                "dateTime": end_time.isoformat(),
                "timeZone": "UTC"
            },
            "extendedProperties": {
                "private": {
                    "onechair_appointment": "true",
                    "appointment_id": appointment_id or ""
                }
            }
        }

        if attendee_email:
            event_data["attendees"] = [{"email": attendee_email}]

        try:
            async with httpx.AsyncClient() as client:
                response = await client.patch(
                    f"{self.calendar_api_base}/calendars/{calendar_id}/events/{event_id}",
                    headers={
                        "Authorization": f"Bearer {access_token}",
                        "Content-Type": "application/json"
                    },
                    json=event_data
                )
                response.raise_for_status()
                return response.json()
        except httpx.HTTPStatusError as e:
            logger.error(f"Google Calendar event update failed: {e}")
            raise ValueError(f"Failed to update calendar event: {e.response.status_code}")
        except Exception as e:
            logger.error(f"Unexpected error updating calendar event: {e}")
            raise ValueError("An unexpected error occurred while updating the calendar event")

    async def delete_calendar_event(
        self,
        access_token: str,
        calendar_id: str,
        event_id: str
    ) -> bool:
        """
        Delete an event from Google Calendar.

        Args:
            access_token: Valid OAuth access token
            calendar_id: Google Calendar ID
            event_id: Google Calendar event ID to delete

        Returns:
            True if successful

        Raises:
            ValueError: If event deletion fails
        """
        try:
            async with httpx.AsyncClient() as client:
                response = await client.delete(
                    f"{self.calendar_api_base}/calendars/{calendar_id}/events/{event_id}",
                    headers={"Authorization": f"Bearer {access_token}"}
                )
                response.raise_for_status()
                return True
        except httpx.HTTPStatusError as e:
            logger.error(f"Google Calendar event deletion failed: {e}")
            raise ValueError(f"Failed to delete calendar event: {e.response.status_code}")
        except Exception as e:
            logger.error(f"Unexpected error deleting calendar event: {e}")
            raise ValueError("An unexpected error occurred while deleting the calendar event")
    
    async def check_availability(
        self,
        access_token: str,
        calendar_id: str,
        start_time: datetime,
        end_time: datetime
    ) -> bool:
        """
        Check if a time slot is available in the calendar.

        Args:
            access_token: Valid OAuth access token
            calendar_id: Google Calendar ID
            start_time: Start of time range to check
            end_time: End of time range to check

        Returns:
            True if available (no conflicting events), False otherwise

        Raises:
            ValueError: If availability check fails
        """
        try:
            logger.info(f"Checking Google Calendar availability for {calendar_id} from {start_time} to {end_time}")
            
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    f"{self.calendar_api_base}/calendars/{calendar_id}/events",
                    headers={
                        "Authorization": f"Bearer {access_token}"
                    },
                    params={
                        "timeMin": start_time.isoformat(),
                        "timeMax": end_time.isoformat(),
                        "singleEvents": True,
                        "orderBy": "startTime"
                    }
                )
                response.raise_for_status()
                data = response.json()

                events = data.get("items", [])
                event_count = len(events)
                logger.info(f"Google Calendar check found {event_count} events in the requested time range")
                
                # If no events found, slot is available
                return event_count == 0
        except httpx.HTTPStatusError as e:
            logger.error(f"Google Calendar availability check failed with HTTP status {e.response.status_code}: {e}")
            raise ValueError(f"Failed to check calendar availability: {e.response.status_code}")
        except Exception as e:
            logger.error(f"Unexpected error checking availability: {e}", exc_info=True)
            raise ValueError("An unexpected error occurred while checking calendar availability")

    async def list_calendars(self, access_token: str) -> list[Dict[str, Any]]:
        """
        List all calendars for the authenticated user.
        
        Args:
            access_token: Valid OAuth access token
            
        Returns:
            List of calendar objects with id, summary, description, etc.
        """
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.calendar_api_base}/users/me/calendarList",
                headers={
                    "Authorization": f"Bearer {access_token}"
                }
            )
            response.raise_for_status()
            data = response.json()
            return data.get("items", [])
    
    async def watch_calendar_events(
        self,
        access_token: str,
        calendar_id: str,
        webhook_url: str,
        channel_id: str,
        channel_token: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Set up push notifications for calendar events.
        
        Args:
            access_token: Valid OAuth access token
            calendar_id: Google Calendar ID
            webhook_url: URL to receive notifications
            channel_id: Unique ID for this notification channel
            channel_token: Optional verification token
            
        Returns:
            Channel creation response with resource ID and expiration
        """
        import uuid
        
        watch_data = {
            "id": channel_id,
            "type": "web_hook",
            "address": webhook_url
        }
        
        if channel_token:
            watch_data["token"] = channel_token
        
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{self.calendar_api_base}/calendars/{calendar_id}/events/watch",
                    headers={
                        "Authorization": f"Bearer {access_token}",
                        "Content-Type": "application/json"
                    },
                    json=watch_data
                )
                response.raise_for_status()
                return response.json()
        except httpx.HTTPStatusError as e:
            logger.error(f"Failed to set up calendar watch: {e}")
            raise ValueError(f"Failed to set up calendar watch: {e.response.status_code}")
        except Exception as e:
            logger.error(f"Unexpected error setting up calendar watch: {e}")
            raise ValueError("An unexpected error occurred while setting up calendar watch")
    
    async def stop_calendar_watch(
        self,
        access_token: str,
        channel_id: str,
        resource_id: str
    ) -> bool:
        """
        Stop watching for calendar events.
        
        Args:
            access_token: Valid OAuth access token
            channel_id: Channel ID to stop watching
            resource_id: Resource ID from the original watch request
            
        Returns:
            True if successful
        """
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{self.calendar_api_base}/channels/stop",
                    headers={
                        "Authorization": f"Bearer {access_token}",
                        "Content-Type": "application/json"
                    },
                    json={
                        "id": channel_id,
                        "resourceId": resource_id
                    }
                )
                response.raise_for_status()
                return True
        except httpx.HTTPStatusError as e:
            logger.error(f"Failed to stop calendar watch: {e}")
            raise ValueError(f"Failed to stop calendar watch: {e.response.status_code}")
        except Exception as e:
            logger.error(f"Unexpected error stopping calendar watch: {e}")
            raise ValueError("An unexpected error occurred while stopping calendar watch")


# Global instance
google_calendar_service = GoogleCalendarOAuthService()
