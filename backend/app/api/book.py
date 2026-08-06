"""
Public booking endpoints — no authentication required.

GET  /book/success            → payment success page
GET  /book/{slug}              → booking page HTML (browser) or stylist info JSON (API)
POST /book/{slug}/chat         → send a message, get a reply
GET  /book/{slug}/messages     → poll for full conversation history
"""
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session
from typing import Optional

from app.core.database import get_db
from app.models.stylist import Stylist
from app.models.conversation import Conversation
from app.api.chat import process_message

router = APIRouter()

# Templates injected by main.py at startup (same pattern as frontend.py)
from fastapi.templating import Jinja2Templates
_templates = None

def set_templates(t: Jinja2Templates):
    global _templates
    _templates = t


class ChatRequest(BaseModel):
    conversation_id: Optional[str] = None  # None → start a new conversation
    message: str


class ChatResponse(BaseModel):
    conversation_id: str
    reply: str
    state: str


@router.get("/book/success")
async def payment_success(
    request: Request,
    conversation_id: str = Query(...),
    db: Session = Depends(get_db),
):
    """
    Success page after Stripe payment completion.
    Shows confirmation and redirects back to the booking conversation.
    """
    conversation = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    stylist = db.query(Stylist).filter(Stylist.id == conversation.stylist_id).first()
    if not stylist:
        raise HTTPException(status_code=404, detail="Stylist not found")

    return _templates.TemplateResponse("payment_success.html", {
        "request": request,
        "stylist_name": stylist.name,
        "bot_name": stylist.bot_name or f"{stylist.name}'s Assistant",
        "slug": stylist.slug,
        "conversation_id": conversation_id,
    })


@router.get("/book/{slug}")
async def get_booking_page(slug: str, request: Request, db: Session = Depends(get_db)):
    """
    Browser requests → render the chat widget HTML page.
    API requests (Accept: application/json) → return stylist info JSON.
    """
    stylist = db.query(Stylist).filter(Stylist.slug == slug).first()
    if not stylist:
        raise HTTPException(status_code=404, detail="Booking page not found")

    # Return JSON if the client explicitly wants it (e.g. the React dev frontend)
    accept = request.headers.get("accept", "")
    if "application/json" in accept and "text/html" not in accept:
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

    # Render the server-side booking page
    bot_name = stylist.bot_name or f"{stylist.name}'s Assistant"
    return _templates.TemplateResponse("booking.html", {
        "request": request,
        "slug": slug,
        "stylist_name": stylist.name,
        "bot_name": bot_name,
        "bot_initial": bot_name[0].upper() if bot_name else "✦",
    })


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
