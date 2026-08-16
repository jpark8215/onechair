from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from typing import Any, Optional

from app.core.database import get_db
from app.core.supabase_auth import get_auth_user, get_current_stylist, AuthUser
from app.core.config import settings
from app.models.stylist import Stylist
from app.models.service import Service
from app.services import get_zip_centroid
from app.utils import generate_unique_slug, generate_bot_name

router = APIRouter()


class ServiceItem(BaseModel):
    name: str
    description: Optional[str] = None
    duration_minutes: int = 60
    price_cents: Optional[int] = None


class StylistCreate(BaseModel):
    name: str
    phone: str
    location_city: str
    business_zip: str = Field(min_length=5, max_length=5)
    timezone: str = None
    services: list[ServiceItem] = Field(default_factory=list)
    service_radius_miles: int = Field(default=30, ge=1, le=200)
    default_deposit_amount: int = Field(default=2000, ge=0)


class StylistUpdate(BaseModel):
    name: Optional[str] = None
    phone: Optional[str] = None
    location_city: Optional[str] = None
    business_zip: Optional[str] = Field(default=None, min_length=5, max_length=5)
    timezone: Optional[str] = None
    services: Optional[list[ServiceItem]] = None
    service_radius_miles: Optional[int] = Field(default=None, ge=1, le=200)
    default_deposit_amount: Optional[int] = Field(default=None, ge=0)
    bot_name: Optional[str] = None


def _stylist_to_dict(stylist: Stylist) -> dict[str, Any]:
    policies = stylist.policies or {}
    return {
        "id": str(stylist.id),
        "name": stylist.name,
        "email": stylist.email,
        "phone": stylist.phone,
        "timezone": stylist.timezone,
        "location_city": stylist.location_city,
        "location_lat": stylist.location_lat,
        "location_lng": stylist.location_lng,
        "business_zip": policies.get("business_zip"),
        "service_radius_miles": policies.get("service_radius_miles", 30),
        "services": stylist.services or [],
        "default_deposit_amount": stylist.default_deposit_amount,
        "slug": stylist.slug,
        "bot_name": stylist.bot_name,
        "stripe_onboarded": stylist.stripe_onboarded,
        "stripe_account_id": stylist.stripe_account_id,
        "google_calendar_connected": bool(stylist.google_refresh_token),
        "booking_url": f"/book/{stylist.slug}" if stylist.slug else None,
        "created_at": stylist.created_at.isoformat() if stylist.created_at else None,
    }


def _apply_location_from_zip(stylist: Stylist, business_zip: str) -> None:
    policies = dict(stylist.policies or {})
    policies["business_zip"] = business_zip
    stylist.policies = policies

    centroid = get_zip_centroid(business_zip)
    if centroid:
        stylist.location_lat, stylist.location_lng = centroid


def _sync_service_table(stylist: Stylist, db: Session) -> None:
    """Sync the Service table with stylist.services JSON field."""
    services_json = stylist.services or []
    
    # Get current service records for this stylist
    existing_services = db.query(Service).filter(Service.stylist_id == stylist.id).all()
    existing_service_names = {s.name for s in existing_services}
    
    # Track which names are in the JSON
    json_service_names = {s.get("name") for s in services_json if s.get("name")}
    
    # Delete services that are no longer in the JSON
    for service in existing_services:
        if service.name not in json_service_names:
            db.delete(service)
    
    # Add or update services from JSON
    for service_data in services_json:
        name = service_data.get("name")
        if not name:
            continue
            
        service = db.query(Service).filter(
            Service.stylist_id == stylist.id,
            Service.name == name
        ).first()
        
        if service:
            # Update existing service
            service.description = service_data.get("description")
            service.duration_minutes = service_data.get("duration_minutes", 60)
            service.price_cents = service_data.get("price_cents")
        else:
            # Create new service
            service = Service(
                stylist_id=stylist.id,
                name=name,
                description=service_data.get("description"),
                duration_minutes=service_data.get("duration_minutes", 60),
                price_cents=service_data.get("price_cents")
            )
            db.add(service)


@router.get("/stylists/me")
async def get_my_profile(current_stylist: Stylist = Depends(get_current_stylist)):
    return _stylist_to_dict(current_stylist)


@router.get("/stylists/me/setup-status")
async def get_setup_status(current_stylist: Stylist = Depends(get_current_stylist)):
    profile = _stylist_to_dict(current_stylist)
    checks = {
        "profile_complete": bool(
            current_stylist.name
            and current_stylist.phone
            and current_stylist.location_city
            and profile.get("business_zip")
        ),
        "location_geocoded": bool(current_stylist.location_lat and current_stylist.location_lng),
        "services_configured": bool(current_stylist.services),
        "stripe_connected": current_stylist.stripe_onboarded,
        "google_calendar_connected": profile["google_calendar_connected"],
    }
    checks["ready_for_bookings"] = all([
        checks["profile_complete"],
        checks["location_geocoded"],
        checks["services_configured"],
        checks["stripe_connected"],
    ])
    return {"checks": checks, "profile": profile}


@router.post("/stylists/me", status_code=status.HTTP_201_CREATED)
async def create_my_profile(
    data: StylistCreate,
    auth_user: AuthUser = Depends(get_auth_user),
    db: Session = Depends(get_db),
):
    existing = db.query(Stylist).filter(Stylist.email == auth_user.email).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Stylist profile already exists")

    slug = generate_unique_slug(data.name, db)
    bot_name = generate_bot_name(data.name)

    stylist = Stylist(
        name=data.name,
        email=auth_user.email,
        phone=data.phone,
        timezone=data.timezone or settings.DEFAULT_TIMEZONE,
        location_city=data.location_city,
        services=[s.model_dump() for s in data.services],
        policies={"service_radius_miles": data.service_radius_miles},
        default_deposit_amount=data.default_deposit_amount,
        slug=slug,
        bot_name=bot_name,
    )
    _apply_location_from_zip(stylist, data.business_zip)

    db.add(stylist)
    db.commit()
    db.refresh(stylist)
    
    # Sync service table with stylist.services
    _sync_service_table(stylist, db)
    db.commit()
    
    return _stylist_to_dict(stylist)


@router.patch("/stylists/me")
async def update_my_profile(
    data: StylistUpdate,
    current_stylist: Stylist = Depends(get_current_stylist),
    db: Session = Depends(get_db),
):
    if data.name is not None:
        current_stylist.name = data.name
    if data.phone is not None:
        current_stylist.phone = data.phone
    if data.location_city is not None:
        current_stylist.location_city = data.location_city
    if data.timezone is not None:
        current_stylist.timezone = data.timezone
    if data.services is not None:
        current_stylist.services = [s.model_dump() for s in data.services]
    if data.default_deposit_amount is not None:
        current_stylist.default_deposit_amount = data.default_deposit_amount
    if data.bot_name is not None:
        current_stylist.bot_name = data.bot_name

    policies = dict(current_stylist.policies or {})
    if data.business_zip is not None:
        _apply_location_from_zip(current_stylist, data.business_zip)
        policies = dict(current_stylist.policies or {})
    if data.service_radius_miles is not None:
        policies["service_radius_miles"] = data.service_radius_miles
    current_stylist.policies = policies

    db.commit()
    db.refresh(current_stylist)
    
    # Sync service table with stylist.services if services were updated
    if data.services is not None:
        _sync_service_table(current_stylist, db)
        db.commit()
    
    return _stylist_to_dict(current_stylist)
