"""
Services layer - external API integrations and internal utilities.

External API services:
- stripe: Stripe Connect and payment processing
- google_calendar: Google Calendar OAuth and API
- gemini: AI conversation service
- resend: Email notifications

Internal utilities:
- location: ZIP code geocoding and distance calculations
"""

from .stripe import stripe_service
from .google_calendar import google_calendar_service
from .gemini import gemini_service
from .resend import resend_service
from .location import get_zip_centroid, calculate_distance_by_zip, calculate_distance_from_coords

__all__ = [
    "stripe_service",
    "google_calendar_service",
    "gemini_service",
    "resend_service",
    "get_zip_centroid",
    "calculate_distance_by_zip",
    "calculate_distance_from_coords",
]