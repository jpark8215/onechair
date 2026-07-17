from fastapi import APIRouter, Request, Response, Form, Depends
from fastapi.responses import RedirectResponse
from typing import Optional
from urllib.parse import quote_plus
from pydantic import BaseModel
import httpx
from app.core.supabase_auth import supabase
from app.core.database import get_db
from app.core.security import encrypt_token
from app.core.config import settings
from app.models.stylist import Stylist
from sqlalchemy.orm import Session

router = APIRouter()


class LoginRequest(BaseModel):
    email: str
    password: str
    action: str = "login"


@router.get("/login")
async def login_page(request: Request):
    return templates.TemplateResponse("login.html", {"request": request})


@router.get("/signup")
async def signup_page(request: Request):
    return templates.TemplateResponse("signup.html", {"request": request})


@router.post("/login")
async def login_post(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
    action: str = Form("login"),
    db: Session = Depends(get_db),
):
    error = None
    
    if action == "login":
        try:
            print(f"Login attempt for email: {email}")
            # Sign in with Supabase
            response = supabase.auth.sign_in_with_password({
                "email": email,
                "password": password
            })
            
            print(f"Supabase response: {response}")
            print(f"Has session: {hasattr(response, 'session')}")
            if hasattr(response, 'session') and response.session:
                print(f"Session has access_token: {hasattr(response.session, 'access_token')}")
            
            if not response.session or not response.session.access_token:
                error = "Invalid email or password"
                print(f"Login failed - no session or access_token")
                return templates.TemplateResponse("login.html", {
                    "request": request,
                    "error": error,
                    "email": email
                })
            
            # Check if stylist profile exists
            stylist = db.query(Stylist).filter(Stylist.email == email).first()
            
            redirect = RedirectResponse(url="/dashboard" if stylist else "/onboarding", status_code=303)
            redirect.set_cookie("sb-access-token", response.session.access_token)
            return redirect
        except Exception as e:
            print(f"Login exception: {str(e)}")
            error = "Invalid email or password"
            return templates.TemplateResponse("login.html", {
                "request": request,
                "error": error,
                "email": email
            })
    
    return templates.TemplateResponse("login.html", {
        "request": request,
        "error": "An error occurred",
        "email": email
    })


@router.post("/signup")
async def signup_post(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
):
    error = None
    
    try:
        # Sign up with Supabase
        response = supabase.auth.sign_up({
            "email": email,
            "password": password
        })
        
        # Check if user already exists
        if hasattr(response, 'user') and response.user and hasattr(response.user, 'identities') and not response.user.identities:
            error = "User already exists"
            return templates.TemplateResponse("signup.html", {
                "request": request,
                "error": error,
                "email": email
            })
        
        # Check if we got a session (auto-login) or need email confirmation
        if response.session and response.session.access_token:
            # Auto-login - redirect to onboarding
            redirect = RedirectResponse(url="/onboarding", status_code=303)
            redirect.set_cookie("sb-access-token", response.session.access_token)
            return redirect
        else:
            # Email confirmation required - redirect to login with message
            return templates.TemplateResponse("login.html", {
                "request": request,
                "message": "Account created! Please check your email to confirm, then sign in.",
                "email": email
            })
    except Exception as e:
        error = f"Sign up failed: {str(e)}"
        return templates.TemplateResponse("signup.html", {
            "request": request,
            "error": error,
            "email": email
        })


@router.get("/onboarding")
async def onboarding_page(request: Request):
    # Check if user is authenticated
    token = request.cookies.get("sb-access-token")
    print(f"Onboarding GET - Token: {token[:20] if token else 'None'}...")
    if not token or token == "auto_session":
        # Clear invalid token and redirect to login
        response = RedirectResponse(url="/login", status_code=303)
        response.delete_cookie("sb-access-token")
        return response
    
    return templates.TemplateResponse("onboarding.html", {
        "request": request,
        "timezone": "America/Chicago",
        "service_radius": 30,
        "deposit_dollars": 20,
        "services": []
    })


@router.post("/onboarding")
async def onboarding_post(
    request: Request,
    name: str = Form(...),
    phone: str = Form(...),
    location_city: str = Form(...),
    business_zip: str = Form(...),
    service_radius: int = Form(30),
    timezone: str = Form("America/Chicago"),
    deposit_dollars: int = Form(20),
    service_name: str = Form(""),
    action: str = Form("submit"),
    services: Optional[str] = Form(None),
    db: Session = Depends(get_db),
):
    token = request.cookies.get("sb-access-token")
    print(f"Onboarding POST - Token: {token[:20] if token else 'None'}...")
    if not token or token == "auto_session":
        # Clear invalid token and redirect to login
        response = RedirectResponse(url="/login", status_code=303)
        response.delete_cookie("sb-access-token")
        return response
    
    error = None
    
    # Parse services from form data
    current_services = []
    if services:
        import json
        try:
            current_services = json.loads(services)
        except:
            pass
    
    if action == "add_service" and service_name:
        try:
            duration_minutes = int(request.form.get("service_duration", 60))
        except (TypeError, ValueError):
            duration_minutes = 60
        current_services.append({"name": service_name, "duration_minutes": duration_minutes})
        return templates.TemplateResponse("onboarding.html", {
            "request": request,
            "name": name,
            "phone": phone,
            "location_city": location_city,
            "business_zip": business_zip,
            "service_radius": service_radius,
            "timezone": timezone,
            "deposit_dollars": deposit_dollars,
            "services": current_services
        })
    
    if action == "remove_service":
        remove_service = request.form.get("remove_service")
        try:
            index = int(remove_service)
            current_services.pop(index)
        except (TypeError, ValueError, IndexError):
            pass
        return templates.TemplateResponse("onboarding.html", {
            "request": request,
            "name": name,
            "phone": phone,
            "location_city": location_city,
            "business_zip": business_zip,
            "service_radius": service_radius,
            "timezone": timezone,
            "deposit_dollars": deposit_dollars,
            "services": current_services
        })
    
    if action == "submit":
        if not current_services:
            error = "Please add at least one service"
            return templates.TemplateResponse("onboarding.html", {
                "request": request,
                "error": error,
                "name": name,
                "phone": phone,
                "location_city": location_city,
                "business_zip": business_zip,
                "service_radius": service_radius,
                "timezone": timezone,
                "deposit_dollars": deposit_dollars,
                "services": current_services
            })
        
        # Get user from Supabase token
        try:
            user = supabase.auth.get_user(token)
            if not user or not user.user:
                error = "Authentication failed"
                return templates.TemplateResponse("onboarding.html", {
                    "request": request,
                    "error": error,
                    "name": name,
                    "phone": phone,
                    "location_city": location_city,
                    "business_zip": business_zip,
                    "service_radius": service_radius,
                    "timezone": timezone,
                    "deposit_dollars": deposit_dollars,
                    "services": current_services
                })
            
            email = user.user.email
            
            # Check if stylist already exists
            existing = db.query(Stylist).filter(Stylist.email == email).first()
            if existing:
                # Profile already exists, redirect to dashboard
                return RedirectResponse(url="/dashboard", status_code=303)
            
            # Create stylist profile
            stylist = Stylist(
                name=name,
                email=email,
                phone=phone,
                timezone=timezone,
                location_city=location_city,
                services=current_services,
                policies={"service_radius_miles": service_radius},
                default_deposit_amount=deposit_dollars * 100,
            )
            # Store business_zip in policies and geocode location
            from app.api.stylists import _apply_location_from_zip
            _apply_location_from_zip(stylist, business_zip)
            
            db.add(stylist)
            db.commit()
            db.refresh(stylist)
            
        except Exception as e:
            error = f"Failed to create profile: {str(e)}"
            return templates.TemplateResponse("onboarding.html", {
                "request": request,
                "error": error,
                "name": name,
                "phone": phone,
                "location_city": location_city,
                "business_zip": business_zip,
                "service_radius": service_radius,
                "timezone": timezone,
                "deposit_dollars": deposit_dollars,
                "services": current_services
            })
        
        return RedirectResponse(url="/dashboard", status_code=303)
    
    return templates.TemplateResponse("onboarding.html", {
        "request": request,
        "name": name,
        "phone": phone,
        "location_city": location_city,
        "business_zip": business_zip,
        "service_radius": service_radius,
        "timezone": timezone,
        "deposit_dollars": deposit_dollars,
        "services": current_services
    })


@router.get("/dashboard")
async def dashboard_page(request: Request, tab: Optional[str] = None):
    token = request.cookies.get("sb-access-token")
    if not token:
        return RedirectResponse(url="/login", status_code=303)
    
    async with httpx.AsyncClient() as client:
        # Get setup status
        status_response = await client.get(
            f"{settings.APP_URL}/api/stylists/me/setup-status",
            headers={"Authorization": f"Bearer {token}"}
        )
        
        if status_response.status_code != 200:
            return RedirectResponse(url="/onboarding", status_code=303)
        
        status_data = status_response.json()
        
        # Get appointments
        appt_response = await client.get(
            f"{settings.APP_URL}/api/appointments",
            headers={"Authorization": f"Bearer {token}"}
        )
        appointments = appt_response.json().get("appointments", []) if appt_response.status_code == 200 else []
        
        profile = status_data.get("profile", {})
        checks = status_data.get("checks", {})
        
        return templates.TemplateResponse("dashboard.html", {
            "request": request,
            "tab": tab or ("appointments" if checks.get("ready_for_bookings") else "setup"),
            "profile": profile,
            "checks": checks,
            "appointments": appointments,
            "location_city": profile.get("location_city", ""),
            "business_zip": profile.get("business_zip", ""),
            "service_radius": profile.get("service_radius_miles", 30),
            "deposit_dollars": (profile.get("default_deposit_amount", 0) // 100),
            "front_office_number": profile.get("front_office_number", ""),
            "services": profile.get("services", []),
            "webhook_url": f"{settings.APP_URL}{profile.get('sms_webhook_url', '')}"
        })


@router.post("/dashboard/location")
async def dashboard_location_post(
    request: Request,
    location_city: str = Form(...),
    business_zip: str = Form(...),
    service_radius: int = Form(...),
    deposit_dollars: int = Form(...),
    front_office_number: str = Form(""),
):
    token = request.cookies.get("sb-access-token")
    if not token:
        return RedirectResponse(url="/login", status_code=303)
    
    async with httpx.AsyncClient() as client:
        response = await client.patch(
            f"{settings.APP_URL}/api/stylists/me",
            json={
                "location_city": location_city,
                "business_zip": business_zip,
                "service_radius_miles": service_radius,
                "default_deposit_amount": deposit_dollars * 100,
                "front_office_number": front_office_number or None
            },
            headers={"Authorization": f"Bearer {token}"}
        )

    success_message = "Payment+settings+saved" if deposit_dollars is not None else "Business+settings+saved"
    return RedirectResponse(url=f"/dashboard?tab=setup&success={success_message}", status_code=303)


@router.post("/dashboard/services")
async def dashboard_services_post(
    request: Request,
    service_name: str = Form(""),
    action: str = Form("save"),
    remove_index: Optional[str] = Form(None),
):
    token = request.cookies.get("sb-access-token")
    if not token:
        return RedirectResponse(url="/login", status_code=303)
    
    # Get current services first
    async with httpx.AsyncClient() as client:
        status_response = await client.get(
            f"{settings.APP_URL}/api/stylists/me/setup-status",
            headers={"Authorization": f"Bearer {token}"}
        )
        profile = status_response.json().get("profile", {})
        services = profile.get("services", [])
        
        if action == "add" and service_name:
            try:
                duration_minutes = int(request.form.get("service_duration", 60))
            except (TypeError, ValueError):
                duration_minutes = 60
            services.append({"name": service_name, "duration_minutes": duration_minutes})
        
        if action == "remove" and remove_index:
            try:
                index = int(remove_index)
                services.pop(index)
            except (TypeError, ValueError, IndexError):
                pass
        
        for key, value in request.form.items():
            if key.startswith("service_duration_"):
                try:
                    index = int(key.split("_", 2)[-1])
                    duration_minutes = int(value)
                    if 0 <= index < len(services):
                        services[index]["duration_minutes"] = duration_minutes
                except (TypeError, ValueError):
                    continue

        if action in {"add", "remove", "save"}:
            response = await client.patch(
                f"{settings.APP_URL}/api/stylists/me",
                json={"services": services},
                headers={"Authorization": f"Bearer {token}"}
            )
        
        return RedirectResponse(url="/dashboard?tab=setup&success=Services+saved", status_code=303)


@router.post("/dashboard/twilio")
async def dashboard_twilio_post(
    request: Request,
    account_sid: str = Form(""),
    auth_token: str = Form(""),
    messaging_service_sid: str = Form(""),
    front_office_number: str = Form(""),
    db: Session = Depends(get_db),
):
    token = request.cookies.get("sb-access-token")
    if not token:
        return RedirectResponse(url="/login", status_code=303)

    try:
        user = supabase.auth.get_user(token)
        if not user or not user.user or not user.user.email:
            return RedirectResponse(url="/dashboard?tab=setup&error=Authentication+failed", status_code=303)

        stylist = db.query(Stylist).filter(Stylist.email == user.user.email).first()
        if not stylist:
            return RedirectResponse(url="/onboarding", status_code=303)

        stylist.twilio_account_sid = encrypt_token(account_sid) if account_sid else None
        stylist.twilio_auth_token = encrypt_token(auth_token) if auth_token else None
        stylist.twilio_messaging_service_sid = messaging_service_sid or None
        stylist.front_office_number = front_office_number or None
        db.add(stylist)
        db.commit()
        db.refresh(stylist)
    except Exception as exc:
        error_message = quote_plus(f"Failed to save Twilio credentials: {exc}")
        return RedirectResponse(url=f"/dashboard?tab=setup&error={error_message}", status_code=303)

    return RedirectResponse(url="/dashboard?tab=setup&success=Twilio+credentials+saved", status_code=303)


@router.post("/logout")
async def logout_post():
    response = RedirectResponse(url="/login", status_code=303)
    response.delete_cookie("sb-access-token")
    return response


@router.get("/auth/google/callback")
async def google_callback(request: Request, code: Optional[str] = None):
    error = None
    if not code:
        error = "Missing authorization code"
    
    if not error:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{settings.APP_URL}/api/auth/google/callback",
                json={"code": code}
            )
            if response.status_code != 200:
                error = response.json().get("detail", "Failed to connect Google Calendar")
    
    if error:
        return templates.TemplateResponse("google_callback.html", {
            "request": request,
            "error": error
        })
    
    return RedirectResponse(url="/dashboard?connected=google", status_code=303)


@router.get("/auth/stripe/callback")
async def stripe_callback(request: Request, code: Optional[str] = None):
    error = None
    if not code:
        error = "Missing authorization code"
    
    if not error:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{settings.APP_URL}/api/auth/stripe/callback",
                json={"code": code}
            )
            if response.status_code != 200:
                error = response.json().get("detail", "Failed to connect Stripe")
    
    if error:
        return templates.TemplateResponse("stripe_callback.html", {
            "request": request,
            "error": error
        })
    
    return RedirectResponse(url="/dashboard?connected=stripe", status_code=303)


# Import templates at module level (will be set by main app)
from fastapi.templating import Jinja2Templates
templates = None

def set_templates(templates_obj):
    global templates
    templates = templates_obj
