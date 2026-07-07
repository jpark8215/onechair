from fastapi import APIRouter, Request, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.webhooks.sms import handle_incoming_sms
from app.services.twilio import twilio_service
from app.models.stylist import Stylist
from app.core.supabase_auth import get_current_active_stylist

router = APIRouter()


@router.post("/webhooks/sms/{stylist_id}")
async def receive_sms_webhook(
    stylist_id: str,
    request: Request,
    db: Session = Depends(get_db)
):
    """
    Receive incoming SMS from Twilio webhook.
    This endpoint should be configured in Twilio as the webhook URL.
    """
    # Process the conversation
    result = await handle_incoming_sms(request, stylist_id, db)
    
    # Get stylist for sending response
    stylist = db.query(Stylist).filter(Stylist.id == stylist_id).first()
    if not stylist:
        raise HTTPException(status_code=404, detail="Stylist not found")
    
    # Send response via Twilio
    form_data = await request.form()
    from_number = form_data.get("From", "").lstrip("+")
    
    try:
        await twilio_service.send_sms(
            to_number=from_number,
            message=result["message"],
            stylist=stylist
        )
    except Exception as e:
        # Log error but don't fail the webhook
        print(f"Failed to send SMS: {e}")
    
    # Return TwiML response (empty since we already sent the message)
    from fastapi.responses import Response
    return Response(content="", media_type="application/xml")


@router.post("/webhooks/sms/test/{stylist_id}")
async def test_sms_webhook(
    stylist_id: str,
    request: Request,
    current_stylist: Stylist = Depends(get_current_active_stylist),
    db: Session = Depends(get_db)
):
    """
    Test endpoint for SMS webhook (requires authentication).
    Only for testing purposes.
    """
    if current_stylist.id != stylist_id:
        raise HTTPException(status_code=403, detail="Can only test your own webhook")
    
    result = await handle_incoming_sms(request, stylist_id, db)
    return result
