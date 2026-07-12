from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.conversation import Conversation
from app.services.location import calculate_distance_from_coords
from app.models.stylist import Stylist
from app.core.supabase_auth import get_current_stylist as get_current_active_stylist

router = APIRouter()


class CustomerZipUpdate(BaseModel):
    zip_code: str


@router.patch("/conversations/{conversation_id}/zip")
async def update_customer_zip(
    conversation_id: str,
    zip_update: CustomerZipUpdate,
    current_stylist: Stylist = Depends(get_current_active_stylist),
    db: Session = Depends(get_db)
):
    """
    Update the customer's ZIP code for a conversation.
    Returns the calculated distance from the stylist if available.
    """
    # Validate ZIP code format
    zip_code = zip_update.zip_code.replace("-", "").replace(" ", "").strip()
    if len(zip_code) != 5 or not zip_code.isdigit():
        raise HTTPException(status_code=400, detail="Invalid ZIP code format. Use 5-digit ZIP.")
    
    # Fetch conversation
    conversation = db.query(Conversation).filter(
        Conversation.id == conversation_id,
        Conversation.stylist_id == current_stylist.id
    ).first()
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")
    
    # Update ZIP code
    conversation.customer_zip = zip_code
    db.commit()
    db.refresh(conversation)
    
    # Calculate distance if stylist has coordinates
    distance = None
    if current_stylist.location_lat and current_stylist.location_lng:
        distance = calculate_distance_from_coords(
            current_stylist.location_lat,
            current_stylist.location_lng,
            zip_code
        )
    
    return {
        "message": "ZIP code updated successfully",
        "zip_code": zip_code,
        "distance_miles": distance
    }


@router.get("/conversations/{conversation_id}/distance")
async def get_distance(
    conversation_id: str,
    current_stylist: Stylist = Depends(get_current_active_stylist),
    db: Session = Depends(get_db)
):
    """
    Get the calculated distance between stylist and customer.
    Requires customer ZIP code and stylist coordinates to be set.
    """
    conversation = db.query(Conversation).filter(
        Conversation.id == conversation_id,
        Conversation.stylist_id == current_stylist.id
    ).first()
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")
    
    if not conversation.customer_zip:
        raise HTTPException(status_code=400, detail="Customer ZIP code not set")
    
    if not current_stylist.location_lat or not current_stylist.location_lng:
        raise HTTPException(status_code=400, detail="Stylist location coordinates not set")
    
    distance = calculate_distance_from_coords(
        current_stylist.location_lat,
        current_stylist.location_lng,
        conversation.customer_zip
    )
    
    if distance is None:
        raise HTTPException(status_code=400, detail="Unable to calculate distance. Invalid ZIP code.")
    
    return {
        "distance_miles": distance,
        "stylist_location": {
            "city": current_stylist.location_city,
            "lat": current_stylist.location_lat,
            "lng": current_stylist.location_lng
        },
        "customer_zip": conversation.customer_zip
    }
