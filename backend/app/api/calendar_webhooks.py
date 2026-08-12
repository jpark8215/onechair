"""
Google Calendar sync endpoints for two-way synchronization.

This module handles both webhook notifications and periodic sync
to keep the database in sync with calendar changes made outside the application.
"""
import logging
from fastapi import APIRouter, Request, HTTPException, Header, Depends
from sqlalchemy.orm import Session
from typing import Optional
from app.core.database import get_db
from app.models.stylist import Stylist
from app.services.calendar_sync_service import sync_calendar_events
from app.core.config import settings
from app.models.appointment import Appointment

logger = logging.getLogger(__name__)

router = APIRouter()

# Google Calendar webhook verification token (set in environment)
WEBHOOK_VERIFICATION_TOKEN = getattr(settings, 'GOOGLE_WEBHOOK_VERIFICATION_TOKEN', None)


@router.post("/sync/calendar")
async def manual_calendar_sync(
    stylist_id: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """
    Manual endpoint to trigger calendar sync for testing or periodic sync.
    If stylist_id is provided, sync only that stylist's calendar.
    Otherwise, sync all stylists with connected calendars.
    """
    try:
        if stylist_id:
            # Sync specific stylist
            stylist = db.query(Stylist).filter(Stylist.id == stylist_id).first()
            if stylist:
                await sync_calendar_events(stylist, db)
                return {"status": "synced", "stylist_id": stylist_id}
            else:
                raise HTTPException(status_code=404, detail="Stylist not found")
        else:
            # Sync all stylists with connected calendars
            stylists = db.query(Stylist).filter(
                Stylist.google_refresh_token.isnot(None),
                Stylist.google_calendar_id.isnot(None)
            ).all()
            
            results = []
            for stylist in stylists:
                try:
                    await sync_calendar_events(stylist, db)
                    results.append({"stylist_id": str(stylist.id), "status": "synced"})
                except Exception as e:
                    logger.error(f"Failed to sync calendar for stylist {stylist.id}: {e}")
                    results.append({"stylist_id": str(stylist.id), "status": "error", "error": str(e)})
            
            return {"status": "completed", "results": results}
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in manual calendar sync: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/webhooks/calendar")
async def calendar_webhook(
    request: Request,
    x_goog_channel_id: Optional[str] = Header(None, alias="X-Goog-Channel-ID"),
    x_goog_channel_token: Optional[str] = Header(None, alias="X-Goog-Channel-Token"),
    x_goog_resource_state: Optional[str] = Header(None, alias="X-Goog-Channel-State"),
    x_goog_resource_uri: Optional[str] = Header(None, alias="X-Goog-Resource-URI"),
    x_goog_message_number: Optional[str] = Header(None, alias="X-Goog-Message-Number"),
    db: Session = Depends(get_db)
):
    """
    Handle Google Calendar push notifications (for production with HTTPS).
    
    This endpoint receives notifications when calendar events change.
    It then syncs those changes to the database.
    
    Note: Webhooks require HTTPS. For development, use the /sync/calendar endpoint.
    """
    try:
        # Verify webhook token if configured
        if WEBHOOK_VERIFICATION_TOKEN and x_goog_channel_token != WEBHOOK_VERIFICATION_TOKEN:
            logger.warning(f"Invalid webhook token: {x_goog_channel_token}")
            raise HTTPException(status_code=403, detail="Invalid webhook token")
        
        # Get channel ID to identify which stylist's calendar changed
        channel_id = x_goog_channel_id
        if not channel_id:
            logger.error("Missing X-Goog-Channel-ID header")
            raise HTTPException(status_code=400, detail="Missing channel ID")
        
        # Find stylist by webhook channel ID
        stylist = db.query(Stylist).filter(
            Stylist.webhook_channel_id == channel_id
        ).first()
        
        if not stylist:
            logger.warning(f"No stylist found for webhook channel ID: {channel_id}")
            # Return 200 to prevent Google from retrying
            return {"status": "received", "message": "Channel not found"}
        
        # Check resource state
        resource_state = x_goog_resource_state
        logger.info(f"Calendar webhook for stylist {stylist.id}, state: {resource_state}")
        
        # Handle different resource states
        if resource_state == "sync":
            # Initial sync notification - can be ignored or used for full sync
            logger.info(f"Initial sync notification for stylist {stylist.id}")
            return {"status": "synced"}
        
        elif resource_state in ["exists", "not_exists"]:
            # Events have changed - perform sync
            await sync_calendar_events(stylist, db)
            return {"status": "synced"}
        
        else:
            logger.warning(f"Unknown resource state: {resource_state}")
            return {"status": "received"}
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error processing calendar webhook: {e}", exc_info=True)
        # Return 200 to prevent Google from retrying on our errors
        return {"status": "error", "message": str(e)}