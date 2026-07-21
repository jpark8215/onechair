"""
Public booking endpoints — no authentication required.

GET  /book/{slug}              → stylist info for the chat widget
POST /book/{slug}/chat         → send a message, get a reply
GET  /book/{slug}/messages     → poll for full conversation history
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session
from typing import Optional

from app.core.database import get_db
from app.models.stylist import Stylist
from app.models.conversation import Conversation
from app.api.chat import process_message

router = APIRouter()


class ChatRequest(BaseModel):
    conversation_id: Optional[str] = None  # None → start a new conversation
    message: str


class ChatResponse(BaseModel):
    conversation_id: str
    reply: str
    state: str


@router.get("/book/{slug}")
async def get_booking_page(slug: str, db: Session = Depends(get_db)):
    """
    Return public stylist info needed to render the booking chat widget.
    No authentication required.
    """
    stylist = db.query(Stylist).filter(Stylist.slug == slug).first()
    if not stylist:
        raise HTTPException(status_code=404, detail="Booking page not found")

    return {
        "stylist_name": stylist.name,
        "bot_name": stylist.bot_name or f"{stylist.name}'s Assistant",
        "location_city": stylist.location_city,
        "services": [
            {
                "name": s.get("name"),
                "duration_minutes": s.get("duration_minutes", 60),
                "price_cents": s.get("price_cents"),
            }
            for s in (stylist.services or [])
        ],
    }


@router.post("/book/{slug}/chat", response_model=ChatResponse)
async def chat(slug: str, body: ChatRequest, db: Session = Depends(get_db)):
    """
    Process one turn of the booking conversation.
    Creates a new conversation if conversation_id is omitted.
    """
    stylist = db.query(Stylist).filter(Stylist.slug == slug).first()
    if not stylist:
        raise HTTPException(status_code=404, detail="Booking page not found")

    # Resolve or create conversation
    conversation: Optional[Conversation] = None
    if body.conversation_id:
        conversation = db.query(Conversation).filter(
            Conversation.id == body.conversation_id,
            Conversation.stylist_id == stylist.id,
        ).first()
        if not conversation:
            raise HTTPException(status_code=404, detail="Conversation not found")

    if not conversation:
        conversation = Conversation(
            stylist_id=stylist.id,
            channel="web",
            state="INIT",
            collected={},
            history=[],
        )
        db.add(conversation)
        db.commit()
        db.refresh(conversation)

    reply, new_state = await process_message(conversation, body.message, stylist, db)

    return ChatResponse(
        conversation_id=str(conversation.id),
        reply=reply,
        state=new_state,
    )


@router.get("/book/{slug}/messages")
async def get_messages(
    slug: str,
    conversation_id: str = Query(...),
    db: Session = Depends(get_db),
):
    """
    Poll for the full message history of a conversation.
    The client calls this every N seconds to refresh.
    """
    stylist = db.query(Stylist).filter(Stylist.slug == slug).first()
    if not stylist:
        raise HTTPException(status_code=404, detail="Booking page not found")

    conversation = db.query(Conversation).filter(
        Conversation.id == conversation_id,
        Conversation.stylist_id == stylist.id,
    ).first()
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    return {
        "conversation_id": str(conversation.id),
        "state": conversation.state,
        "history": conversation.history,
    }
