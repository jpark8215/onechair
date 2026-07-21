from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.conversation import Conversation
from app.models.stylist import Stylist
from app.core.supabase_auth import get_current_stylist

router = APIRouter()


@router.get("/conversations")
async def list_conversations(
    current_stylist: Stylist = Depends(get_current_stylist),
    db: Session = Depends(get_db),
    limit: int = 50,
    offset: int = 0,
):
    """List recent conversations for the authenticated stylist."""
    conversations = (
        db.query(Conversation)
        .filter(Conversation.stylist_id == current_stylist.id)
        .order_by(Conversation.last_message_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return {
        "conversations": [
            {
                "id": str(c.id),
                "state": c.state,
                "client_name": c.client_name,
                "client_email": c.client_email,
                "client_phone": c.client_phone,
                "last_message_at": c.last_message_at.isoformat() if c.last_message_at else None,
                "created_at": c.created_at.isoformat() if c.created_at else None,
            }
            for c in conversations
        ],
        "count": len(conversations),
    }


@router.get("/conversations/{conversation_id}")
async def get_conversation(
    conversation_id: str,
    current_stylist: Stylist = Depends(get_current_stylist),
    db: Session = Depends(get_db),
):
    """Get a single conversation with full history."""
    conversation = (
        db.query(Conversation)
        .filter(
            Conversation.id == conversation_id,
            Conversation.stylist_id == current_stylist.id,
        )
        .first()
    )
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    return {
        "id": str(conversation.id),
        "state": conversation.state,
        "client_name": conversation.client_name,
        "client_email": conversation.client_email,
        "client_phone": conversation.client_phone,
        "collected": conversation.collected,
        "history": conversation.history,
        "last_message_at": conversation.last_message_at.isoformat() if conversation.last_message_at else None,
        "created_at": conversation.created_at.isoformat() if conversation.created_at else None,
    }
