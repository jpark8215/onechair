from fastapi import Request, HTTPException
from sqlalchemy.orm import Session
from datetime import datetime
from app.core.database import get_db
from app.models.conversation import Conversation
from app.models.stylist import Stylist
from app.services.location import calculate_distance_from_coords
from app.services.gemini import gemini_service
from app.services.google_calendar import google_calendar_service
from app.core.security import decrypt_token
from app.utils.datetime_parser import parse_datetime
import logging
import re

logger = logging.getLogger(__name__)


async def handle_incoming_sms(request: Request, stylist_id: str, db: Session):
    """
    Handle incoming SMS from Twilio webhook.
    This is the main conversation loop for the AI receptionist.
    """
    # Parse Twilio webhook data
    form_data = await request.form()
    from_number = form_data.get("From", "").lstrip("+")
    body = form_data.get("Body", "").strip()
    
    logger.info(f"Received SMS from {from_number} for stylist {stylist_id}: {body[:50]}...")
    
    # Find or create conversation
    conversation = db.query(Conversation).filter(
        Conversation.customer_phone == from_number,
        Conversation.stylist_id == stylist_id
    ).order_by(Conversation.created_at.desc()).first()
    
    if not conversation:
        # Create new conversation
        conversation = Conversation(
            stylist_id=stylist_id,
            customer_phone=from_number,
            state="INIT",
            collected={},
            history=[]
        )
        db.add(conversation)
        db.commit()
        db.refresh(conversation)
        logger.info(f"Created new conversation {conversation.id} for {from_number}")
    
    # Add user message to history
    conversation.history.append({"role": "user", "content": body})
    conversation.last_message_at = datetime.utcnow()
    
    # Get stylist info
    stylist = db.query(Stylist).filter(Stylist.id == stylist_id).first()
    if not stylist:
        logger.error(f"Stylist {stylist_id} not found")
        raise HTTPException(status_code=404, detail="Stylist not found")
    
    # Process based on state
    response = await process_conversation_state(conversation, body, stylist, db)
    
    # Add AI response to history
    conversation.history.append({"role": "assistant", "content": response})
    db.commit()
    
    logger.info(f"Conversation {conversation.id} state: {conversation.state}, response: {response[:50]}...")
    
    return {"message": response}


async def process_conversation_state(
    conversation: Conversation,
    user_message: str,
    stylist: Stylist,
    db: Session
) -> str:
    """
    Process the conversation based on current state.
    """
    state = conversation.state
    
    # State machine
    if state == "INIT":
        return await handle_init_state(conversation, stylist, db)
    
    elif state == "COLLECTING_ZIP":
        return await handle_zip_collection(conversation, user_message, stylist, db)
    
    elif state == "COLLECTING_SERVICE":
        return await handle_service_collection(conversation, user_message, stylist, db)
    
    elif state == "COLLECTING_DATETIME":
        return await handle_datetime_collection(conversation, user_message, stylist, db)
    
    elif state == "COLLECTING_NAME":
        return await handle_name_collection(conversation, user_message, stylist, db)
    
    elif state == "CONFIRMING":
        return await handle_confirmation(conversation, user_message, stylist, db)
    
    elif state == "OUT_OF_SERVICE_AREA":
        return await handle_out_of_service(conversation, user_message, stylist, db)
    
    elif state == "AWAITING_PAYMENT_CONFIRMATION":
        return await handle_awaiting_payment(conversation, user_message, stylist, db)
    
    else:
        # Use AI for general conversation
        return await get_ai_response(conversation, user_message, stylist)


async def handle_init_state(conversation: Conversation, stylist: Stylist, db: Session) -> str:
    """Handle initial state - ask for ZIP code."""
    conversation.state = "COLLECTING_ZIP"
    db.commit()
    return f"Hi! Thanks for texting {stylist.name}. What's your ZIP code? This helps me check if you're within service area."


async def handle_zip_collection(
    conversation: Conversation,
    user_message: str,
    stylist: Stylist,
    db: Session
) -> str:
    """Handle ZIP code collection and validation."""
    zip_code = re.sub(r"[^\d]", "", user_message)
    
    if len(zip_code) != 5:
        return "Please enter a valid 5-digit ZIP code (e.g., 60601)"
    
    conversation.customer_zip = zip_code
    
    # Calculate distance
    if stylist.location_lat and stylist.location_lng:
        distance = calculate_distance_from_coords(
            stylist.location_lat,
            stylist.location_lng,
            zip_code
        )
        
        service_radius = (stylist.policies or {}).get("service_radius_miles", 30)
        if distance and distance > service_radius:
            conversation.state = "OUT_OF_SERVICE_AREA"
            conversation.collected["distance_miles"] = distance
            db.commit()
            return (
                f"You're {distance:.1f} miles away, which is outside our "
                f"{service_radius}-mile service area. Would you like to update your ZIP code?"
            )
        
        conversation.collected["distance_miles"] = distance
        conversation.collected["zip_code"] = zip_code
    
    conversation.state = "COLLECTING_SERVICE"
    db.commit()
    
    # Get services list
    services = stylist.services or []
    if services:
        service_names = ", ".join([s.get("name", "Unknown") for s in services[:5]])
        return f"Thanks! You're within service area. What service are you looking for? We offer: {service_names}"
    
    return "Thanks! You're within service area. What service are you looking for?"


async def handle_service_collection(
    conversation: Conversation,
    user_message: str,
    stylist: Stylist,
    db: Session
) -> str:
    """Handle service selection."""
    conversation.collected["service"] = user_message
    conversation.state = "COLLECTING_DATETIME"
    db.commit()
    return "Great! What date and time would you prefer for your appointment?"


async def handle_datetime_collection(
    conversation: Conversation,
    user_message: str,
    stylist: Stylist,
    db: Session
) -> str:
    """Handle date/time collection and availability check."""
    # Try to parse date/time
    parsed_datetime = parse_datetime(user_message)
    
    if parsed_datetime:
        start_time, end_time = parsed_datetime
        conversation.collected["requested_datetime"] = user_message
        conversation.collected["start_time"] = start_time.isoformat()
        conversation.collected["end_time"] = end_time.isoformat()
        
        # Check availability if calendar is connected
        if stylist.google_refresh_token:
            try:
                if not stylist.google_calendar_id:
                    conversation.state = "COLLECTING_DATETIME"
                    db.commit()
                    return "Calendar not configured. Please contact the stylist to set up their calendar."
                
                access_token = await google_calendar_service.get_valid_access_token(stylist, db)
                is_available = await google_calendar_service.check_availability(
                    access_token=access_token,
                    calendar_id=stylist.google_calendar_id,
                    start_time=start_time,
                    end_time=end_time
                )
                
                if not is_available:
                    conversation.state = "COLLECTING_DATETIME"
                    db.commit()
                    return "Sorry, that time slot is already booked. Would you like to try a different time?"
            except Exception as e:
                # If calendar check fails, proceed anyway
                pass
        
        conversation.state = "COLLECTING_NAME"
        db.commit()
        return "Perfect! What's your name so I can book the appointment?"
    else:
        # Couldn't parse, use AI to help
        conversation.collected["requested_datetime"] = user_message
        conversation.state = "COLLECTING_NAME"
        db.commit()
        return "I got that. What's your name so I can book the appointment?"


async def handle_name_collection(
    conversation: Conversation,
    user_message: str,
    stylist: Stylist,
    db: Session
) -> str:
    """Handle name collection and move to confirmation."""
    conversation.collected["client_name"] = user_message
    conversation.state = "CONFIRMING"
    db.commit()
    
    # Build confirmation message
    service = conversation.collected.get("service", "your service")
    datetime_str = conversation.collected.get("requested_datetime", "your requested time")
    name = conversation.collected.get("client_name", "")
    
    return f"Please confirm: Book {service} for {name} at {datetime_str}? Reply YES to confirm or NO to change."


async def handle_confirmation(
    conversation: Conversation,
    user_message: str,
    stylist: Stylist,
    db: Session
) -> str:
    """Handle booking confirmation."""
    if user_message.lower() in ["yes", "y", "confirm", "confirmed"]:
        # Check if stylist has Stripe connected
        if not stylist.stripe_account_id or not stylist.stripe_onboarded:
            # Fallback: skip payment if Stripe not connected
            conversation.state = "BOOKED"
            db.commit()
            return "Payment system not configured. Your appointment is confirmed! You'll receive a confirmation shortly."
        
        # Create Stripe Checkout session immediately
        from app.services.stripe import stripe_service
        from app.services.twilio import twilio_service
        
        deposit_amount = stylist.default_deposit_amount
        deposit_dollars = deposit_amount / 100
        
        # Store deposit amount
        conversation.collected["deposit_amount_cents"] = deposit_amount
        
        try:
            # Create checkout session with conversation_id in metadata
            session = stripe_service.create_checkout_session(
                stylist_stripe_account_id=stylist.stripe_account_id,
                amount=deposit_amount,
                metadata={"conversation_id": str(conversation.id)}
            )
            
            # Send payment link via SMS
            payment_link = session.url
            await twilio_service.send_sms(
                to_number=conversation.customer_phone,
                message=f"Complete your ${deposit_dollars:.2f} deposit payment here: {payment_link}",
                stylist=stylist
            )
            
            conversation.state = "AWAITING_PAYMENT_CONFIRMATION"
            conversation.collected["stripe_session_id"] = session.id
            db.commit()
            
            return "I've sent you a payment link. Please complete the deposit to confirm your appointment."
            
        except Exception as e:
            # If Stripe fails, skip payment for now
            conversation.state = "BOOKED"
            db.commit()
            return f"Payment system error: {str(e)}. Your appointment is confirmed! You'll receive a confirmation shortly."
    
    elif user_message.lower() in ["no", "n", "change"]:
        conversation.state = "COLLECTING_DATETIME"
        conversation.collected["requested_datetime"] = None
        db.commit()
        return "No problem. What date and time would work better for you?"
    
    else:
        return "Please reply YES to confirm or NO to change your appointment."


async def handle_awaiting_payment(
    conversation: Conversation,
    user_message: str,
    stylist: Stylist,
    db: Session
) -> str:
    """Handle messages while waiting for payment confirmation."""
    return "Please complete the payment using the link I sent you to confirm your appointment. Let me know once you've paid or if you need help."


async def handle_out_of_service(
    conversation: Conversation,
    user_message: str,
    stylist: Stylist,
    db: Session
) -> str:
    """Handle out of service area responses."""
    if "update" in user_message.lower() or "change" in user_message.lower():
        conversation.state = "COLLECTING_ZIP"
        conversation.customer_zip = None
        conversation.collected["distance_miles"] = None
        db.commit()
        return "What's your ZIP code?"
    else:
        conversation.state = "ENDED"
        db.commit()
        return "No problem. Feel free to text us if you're in the area!"


async def get_ai_response(
    conversation: Conversation,
    user_message: str,
    stylist: Stylist
) -> str:
    """Use Gemini AI to generate a response for general conversation."""
    # Build system instruction
    system_instruction = gemini_service.get_booking_system_instruction({
        "name": stylist.name,
        "services": stylist.services
    })
    
    # Build messages
    messages = gemini_service.build_conversation_messages(
        conversation.history,
        user_message,
        {"name": stylist.name, "services": stylist.services}
    )
    
    # Generate response
    response = await gemini_service.generate_response(messages, system_instruction)
    return response
