"""
OAuth utility functions for common OAuth patterns.
"""
from typing import Dict, Any
from urllib.parse import urlencode
from app.core.config import settings


def build_oauth_url(
    auth_endpoint: str,
    client_id: str,
    redirect_uri: str,
    scope: str,
    response_type: str = "code",
    additional_params: Dict[str, str] = None
) -> str:
    """
    Build an OAuth authorization URL.
    
    Args:
        auth_endpoint: OAuth provider's authorization endpoint
        client_id: OAuth client ID
        redirect_uri: OAuth redirect URI
        scope: OAuth scope
        response_type: OAuth response type (default: code)
        additional_params: Additional query parameters
        
    Returns:
        Complete OAuth authorization URL
    """
    params = {
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "scope": scope,
        "response_type": response_type,
    }
    
    if additional_params:
        params.update(additional_params)
    
    return f"{auth_endpoint}?{urlencode(params)}"


async def exchange_oauth_code(
    token_endpoint: str,
    code: str,
    client_id: str,
    client_secret: str,
    redirect_uri: str,
    grant_type: str = "authorization_code"
) -> Dict[str, Any]:
    """
    Exchange OAuth authorization code for tokens.
    
    Args:
        token_endpoint: OAuth provider's token endpoint
        code: Authorization code from OAuth callback
        client_id: OAuth client ID
        client_secret: OAuth client secret
        redirect_uri: OAuth redirect URI
        grant_type: OAuth grant type (default: authorization_code)
        
    Returns:
        Token response data from OAuth provider
    """
    import httpx
    
    async with httpx.AsyncClient() as client:
        response = await client.post(
            token_endpoint,
            data={
                "code": code,
                "client_id": client_id,
                "client_secret": client_secret,
                "redirect_uri": redirect_uri,
                "grant_type": grant_type
            }
        )
        response.raise_for_status()
        return response.json()
