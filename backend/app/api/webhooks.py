from fastapi import APIRouter, Request, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.webhooks.sms import handle_incoming_sms
from app.services.twilio import twilio_service
from app.models.stylist import Stylist
from app.models.webhook_log import WebhookLog
from app.core.supabase_auth import get_current_stylist as get_current_active_stylist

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
    # Get stylist for signature verification
    stylist = db.query(Stylist).filter(Stylist.id == stylist_id).first()
    if not stylist:
        raise HTTPException(status_code=404, detail="Stylist not found")
    
    # Read form data (can only be read once)
    form_data = dict(await request.form())
    
    # Verify Twilio signature
    signature = request.headers.get("X-Twilio-Signature", "")
    if signature:
        try:
            account_sid, auth_token, _ = twilio_service.get_twilio_credentials(stylist)
            url = str(request.url)
            
            if not twilio_service.verify_webhook_signature(url, form_data, signature, auth_token):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Invalid webhook signature"
                )
        except ValueError:
            # If credentials are not available, skip verification (for testing)
            pass
    
    # Check idempotency - prevent duplicate processing
    message_sid = form_data.get("MessageSid")
    if message_sid:
        existing_log = db.query(WebhookLog).filter(
            WebhookLog.webhook_type == "twilio",
            WebhookLog.webhook_id == message_sid
        ).first()
        
        if existing_log:
            # Already processed, return success
            from fastapi.responses import Response
            return Response(content="", media_type="application/xml")
        
        # Log the webhook for idempotency
        webhook_log = WebhookLog(
            webhook_type="twilio",
            webhook_id=message_sid,
            processed="processing"
        )
        db.add(webhook_log)
        db.commit()
    
    # Process the conversation
    try:
        result = await handle_incoming_sms(request, stylist_id, db)
        
        # Send response via Twilio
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
        
        # Mark as processed
        if message_sid:
            webhook_log.processed = "completed"
            db.commit()
    except Exception as e:
        # Mark as failed
        if message_sid:
            webhook_log.processed = "failed"
            webhook_log.error_message = str(e)
            db.commit()
        raise
    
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
