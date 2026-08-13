"""
Background calendar sync service for automatic periodic synchronization.
"""
import asyncio
import logging
import httpx
from datetime import datetime, timezone, timedelta
from dateutil import parser as date_parser
from sqlalchemy.orm import Session
from app.core.database import SessionLocal
from app.models.stylist import Stylist
from app.models.appointment import Appointment
from app.services.google_calendar import google_calendar_service

logger = logging.getLogger(__name__)

# Sync interval in seconds (1 minute for more responsive updates)
SYNC_INTERVAL = 60

async def sync_calendar_events(stylist, db):
    """
    Sync calendar events from Google Calendar to database.
    """
    try:
        if not stylist.google_refresh_token or not stylist.google_calendar_id:
            logger.info(f"Stylist {stylist.id} does not have Google Calendar connected")
            return
        
        # Get valid access token
        access_token = await google_calendar_service.get_valid_access_token(stylist, db)
        
        # Fetch events from Google Calendar
        # Use a wider time range to catch rescheduled events
        from datetime import datetime, timedelta
        time_min = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat()
        time_max = (datetime.now(timezone.utc) + timedelta(days=365)).isoformat()
        
        params = {
            "timeMin": time_min,
            "timeMax": time_max,
            "singleEvents": True,
            "orderBy": "startTime"
        }
        
        # Disable incremental sync for now to ensure we catch all changes
        # if stylist.calendar_sync_token:
        #     params["syncToken"] = stylist.calendar_sync_token
        
        # Fetch events
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{google_calendar_service.calendar_api_base}/calendars/{stylist.google_calendar_id}/events",
                headers={"Authorization": f"Bearer {access_token}"},
                params=params
            )
            response.raise_for_status()
            data = response.json()
        
        # Don't update sync token for now to ensure full syncs
        # if "nextSyncToken" in data:
        #     stylist.calendar_sync_token = data["nextSyncToken"]
        #     db.commit()
        
        events = data.get("items", [])
        logger.info(f"Fetched {len(events)} events from Google Calendar for stylist {stylist.id}")
        
        # Get existing appointments from database
        existing_appointments = db.query(Appointment).filter(
            Appointment.stylist_id == stylist.id,
            Appointment.google_event_id.isnot(None)
        ).all()
        
        # Create mapping of google_event_id -> appointment
        appointment_map = {appt.google_event_id: appt for appt in existing_appointments}
        
        # Track which Google event IDs we've seen
        seen_event_ids = set()
        
        # Process each Google Calendar event
        for event in events:
            event_id = event.get("id")
            if not event_id:
                continue
            
            seen_event_ids.add(event_id)
            
            # Parse event times
            start = event.get("start", {})
            end = event.get("end", {})
            
            # Handle both dateTime and date formats
            if "dateTime" in start:
                start_time = start["dateTime"]
            elif "date" in start:
                start_time = f"{start['date']}T00:00:00Z"
            else:
                continue
            
            if "dateTime" in end:
                end_time = end["dateTime"]
            elif "date" in end:
                end_time = f"{end['date']}T23:59:59Z"
            else:
                continue
            
            # Convert to datetime objects
            try:
                start_dt = date_parser.parse(start_time)
                end_dt = date_parser.parse(end_time)
            except Exception as e:
                logger.error(f"Failed to parse event times: {e}")
                continue
            
            # Check if this is a OneChair appointment (has our custom property)
            is_onechair_event = False
            extended_properties = event.get("extendedProperties", {})
            if extended_properties.get("private", {}).get("onechair_appointment") == "true":
                is_onechair_event = True
            
            # Also check if this event matches an existing appointment by time
            # This handles events created before we added the custom property
            matching_appointment = None
            if not is_onechair_event:
                # Try to match by time
                for appt in existing_appointments:
                    if appt.start_time == start_dt and appt.end_time == end_dt:
                        matching_appointment = appt
                        break
            
            # Check if appointment exists in database
            appointment = appointment_map.get(event_id)
            
            # If no appointment by event ID, try to match by time for backward compatibility
            if not appointment and matching_appointment:
                appointment = matching_appointment
                # Update the appointment with the event ID for future syncs
                appointment.google_event_id = event_id
                db.commit()
                logger.info(f"Linked appointment {appointment.id} to event {event_id}")
            
            # Parse event status
            event_status = event.get("status", "confirmed")
            
            if event_status == "cancelled":
                # Event was cancelled in Google Calendar
                if appointment and appointment.status != "cancelled":
                    logger.info(f"Cancelling appointment {appointment.id} based on Google Calendar")
                    appointment.status = "cancelled"
                    db.commit()
            else:
                # Event exists or was modified
                if appointment:
                    # Update existing appointment times and status if they changed
                    if appointment.status != "confirmed":
                        appointment.status = "confirmed"
                        db.commit()
                        logger.info(f"Restored appointment {appointment.id} to confirmed status")
                    
                    if appointment.start_time != start_dt or appointment.end_time != end_dt:
                        appointment.start_time = start_dt
                        appointment.end_time = end_dt
                        db.commit()
                        logger.info(f"Updated appointment {appointment.id} times from Google Calendar (reschedule)")
                else:
                    # New event - ignore for now (only sync OneChair events)
                    if is_onechair_event:
                        logger.warning(f"New OneChair event found in calendar: {event_id}")
        
        # Check for appointments that were deleted from calendar
        for event_id, appointment in appointment_map.items():
            if event_id not in seen_event_ids:
                # Appointment exists in DB but not in calendar
                # Only mark as cancelled if it's not recently created (give Google time to index)
                import datetime
                time_since_creation = datetime.datetime.now(datetime.timezone.utc) - appointment.created_at
                if time_since_creation.total_seconds() > 60:  # 1 minute grace period
                    logger.info(f"Appointment {appointment.id} not found in calendar, marking as cancelled")
                    appointment.status = "cancelled"
                    db.commit()
                else:
                    logger.info(f"Appointment {appointment.id} is recently created, skipping cancellation check")
        
        logger.info(f"Calendar sync completed for stylist {stylist.id}")
        
    except Exception as e:
        logger.error(f"Error syncing calendar events: {e}")
        raise

class CalendarSyncService:
    """Background service for periodic calendar synchronization."""
    
    def __init__(self):
        self.running = False
        self.task = None
    
    async def start(self):
        """Start the background sync service."""
        if self.running:
            logger.warning("Calendar sync service is already running")
            return
        
        self.running = True
        self.task = asyncio.create_task(self._sync_loop())
        logger.info("Calendar sync service started with 5-minute interval")
    
    async def stop(self):
        """Stop the background sync service."""
        if not self.running:
            return
        
        self.running = False
        if self.task:
            self.task.cancel()
            try:
                await self.task
            except asyncio.CancelledError:
                pass
        
        logger.info("Calendar sync service stopped")
    
    async def _sync_loop(self):
        """Main sync loop that runs periodically."""
        while self.running:
            try:
                logger.info("Running periodic calendar sync...")
                await self.sync_all_stylists()
                logger.info("Periodic calendar sync completed")
            except Exception as e:
                logger.error(f"Error in periodic calendar sync: {e}", exc_info=True)
            
            # Wait for next sync interval
            await asyncio.sleep(SYNC_INTERVAL)
    
    async def sync_all_stylists(self):
        """Sync calendars for all stylists with Google Calendar connected."""
        db = SessionLocal()
        try:
            stylists = db.query(Stylist).filter(
                Stylist.google_refresh_token.isnot(None),
                Stylist.google_calendar_id.isnot(None)
            ).all()
            
            logger.info(f"Syncing calendars for {len(stylists)} stylists")
            
            for stylist in stylists:
                try:
                    await sync_calendar_events(stylist, db)
                    logger.info(f"Successfully synced calendar for stylist {stylist.name}")
                except Exception as e:
                    logger.error(f"Failed to sync calendar for stylist {stylist.id}: {e}")
                    # Continue with next stylist even if one fails
                    
        finally:
            db.close()

# Global instance
calendar_sync_service = CalendarSyncService()