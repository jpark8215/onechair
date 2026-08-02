from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse
from typing import Optional
import httpx

router = APIRouter()

# Templates injected by main.py at startup
from fastapi.templating import Jinja2Templates
_templates = None

def set_templates(t: Jinja2Templates):
    global _templates
    _templates = t


@router.get("/login")
async def login_page(request: Request):
    return _templates.TemplateResponse("login.html", {"request": request})


@router.get("/signup")
async def signup_page(request: Request):
    return _templates.TemplateResponse("signup.html", {"request": request})


@router.get("/onboarding")
async def onboarding_page(request: Request):
    return _templates.TemplateResponse("onboarding.html", {
        "request": request,
        "timezone": "America/Chicago",
        "service_radius": 30,
        "deposit_dollars": 20,
        "services": []
    })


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
        return _templates.TemplateResponse("google_callback.html", {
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
        return _templates.TemplateResponse("stripe_callback.html", {
            "request": request,
            "error": error
        })
    
    return RedirectResponse(url="/dashboard?connected=stripe", status_code=303)
