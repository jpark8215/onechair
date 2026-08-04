from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse
from typing import Optional
from app.core.config import settings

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
    # Redirect to frontend with the code parameter for React to handle
    if code:
        return RedirectResponse(url=f"{settings.FRONTEND_URL}/auth/google/callback?code={code}", status_code=303)
    else:
        return RedirectResponse(url=f"{settings.FRONTEND_URL}/dashboard?error=missing_code", status_code=303)




