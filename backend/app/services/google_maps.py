"""
Google Maps OAuth service for geocoding.

This service handles OAuth token management for Google Maps API,
including token refresh and geocoding requests.
"""
import httpx
from datetime import datetime, timedelta
from app.core.security import encrypt_token, decrypt_token
from app.core.config import settings
from typing import Optional, Dict, Any, Tuple


class GoogleMapsOAuthService:
    """Service for managing Google Maps OAuth tokens and geocoding."""
    
    def __init__(self):
        self.token_url = "https://oauth2.googleapis.com/token"
        self.geocode_url = "https://maps.googleapis.com/maps/api/geocode/json"
    
    async def exchange_code_for_tokens(self, code: str) -> Dict[str, Any]:
        """
        Exchange OAuth authorization code for access and refresh tokens.
        
        Args:
            code: OAuth authorization code from Google
            
        Returns:
            Dict with access_token, refresh_token, expires_in
        """
        async with httpx.AsyncClient() as client:
            response = await client.post(
                self.token_url,
                data={
                    "code": code,
                    "client_id": settings.GOOGLE_CLIENT_ID,
                    "client_secret": settings.GOOGLE_CLIENT_SECRET,
                    "redirect_uri": settings.GOOGLE_REDIRECT_URI,
                    "grant_type": "authorization_code"
                }
            )
            response.raise_for_status()
            return response.json()
    
    async def refresh_access_token(self, refresh_token: str) -> Dict[str, Any]:
        """
        Refresh an expired access token using the refresh token.
        
        Args:
            refresh_token: Encrypted or plain refresh token
            
        Returns:
            Dict with access_token, expires_in (and new refresh_token if provided)
        """
        # Decrypt if encrypted
        try:
            decrypted_token = decrypt_token(refresh_token)
        except:
            decrypted_token = refresh_token
        
        async with httpx.AsyncClient() as client:
            response = await client.post(
                self.token_url,
                data={
                    "refresh_token": decrypted_token,
                    "client_id": settings.GOOGLE_CLIENT_ID,
                    "client_secret": settings.GOOGLE_CLIENT_SECRET,
                    "grant_type": "refresh_token"
                }
            )
            response.raise_for_status()
            return response.json()
    
    async def get_valid_access_token(self, stylist: Any) -> str:
        """
        Get a valid access token for a stylist, refreshing if necessary.
        
        Args:
            stylist: Stylist model instance
            
        Returns:
            Valid access token
            
        Raises:
            ValueError: If stylist has no Google Maps OAuth configured
        """
        if not stylist.google_maps_access_token:
            raise ValueError("Stylist has not connected Google Maps")
        
        # Check if token is expired or will expire soon (within 5 minutes)
        now = datetime.utcnow()
        if stylist.google_maps_token_expiry and stylist.google_maps_token_expiry < now + timedelta(minutes=5):
            # Token needs refresh
            token_data = await self.refresh_access_token(stylist.google_maps_refresh_token)
            
            # TODO: Update stylist record with new tokens
            # This would require database session injection
            # For now, return the refreshed token
            
            access_token = token_data.get("access_token")
            expires_in = token_data.get("expires_in", 3600)
            expiry_time = now + timedelta(seconds=expires_in)
            
            return access_token
        
        # Token is still valid
        return decrypt_token(stylist.google_maps_access_token)
    
    async def geocode_address(self, address: str, access_token: str) -> Optional[Tuple[float, float]]:
        """
        Geocode an address using OAuth access token.
        
        Args:
            address: Address string to geocode
            access_token: Valid OAuth access token
            
        Returns:
            Tuple of (latitude, longitude) or None if geocoding fails
        """
        async with httpx.AsyncClient() as client:
            response = await client.get(
                self.geocode_url,
                params={
                    "address": address,
                    "access_token": access_token
                }
            )
            response.raise_for_status()
            data = response.json()
            
            if data.get("status") == "OK" and data.get("results"):
                location = data["results"][0]["geometry"]["location"]
                return (location["lat"], location["lng"])
            
            return None
    
    async def calculate_distance(
        self, 
        origin_lat: float, 
        origin_lng: float,
        dest_lat: float,
        dest_lng: float,
        access_token: str
    ) -> Optional[float]:
        """
        Calculate distance between two coordinates using Google Maps Distance Matrix API.
        
        Args:
            origin_lat, origin_lng: Origin coordinates
            dest_lat, dest_lng: Destination coordinates
            access_token: Valid OAuth access token
            
        Returns:
            Distance in miles or None if calculation fails
        """
        distance_url = "https://maps.googleapis.com/maps/api/distancematrix/json"
        
        async with httpx.AsyncClient() as client:
            response = await client.get(
                distance_url,
                params={
                    "origins": f"{origin_lat},{origin_lng}",
                    "destinations": f"{dest_lat},{dest_lng}",
                    "access_token": access_token,
                    "units": "imperial"
                }
            )
            response.raise_for_status()
            data = response.json()
            
            if data.get("status") == "OK" and data.get("rows"):
                element = data["rows"][0]["elements"][0]
                if element.get("status") == "OK":
                    distance_meters = element["distance"]["value"]
                    return distance_meters / 1609.344  # Convert to miles
            
            return None


# Global instance
google_maps_service = GoogleMapsOAuthService()
