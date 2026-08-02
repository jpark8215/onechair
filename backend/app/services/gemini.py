"""
Gemini AI service for conversation handling using Google AI Studio API.

This service handles AI-powered conversation for the SMS booking system.
"""
import httpx
import logging
from app.core.config import settings
from typing import List, Dict, Any, Optional

logger = logging.getLogger(__name__)


class GeminiAIService:
    """Service for interacting with Gemini AI via Google AI Studio API."""
    
    def __init__(self):
        self.api_url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.GEMINI_MODEL}:generateContent"
        self.api_key = settings.GOOGLE_AI_STUDIO_API_KEY
    
    async def generate_response(
        self,
        messages: List[Dict[str, str]],
        system_instruction: Optional[str] = None
    ) -> str:
        """
        Generate a response from Gemini AI.

        Args:
            messages: List of message dicts with 'role' and 'content'
            system_instruction: Optional system instruction for the AI

        Returns:
            Generated text response

        Raises:
            ValueError: If response generation fails
        """
        payload = {
            "contents": messages
        }

        if system_instruction:
            payload["systemInstruction"] = {
                "parts": [{"text": system_instruction}]
            }

        params = {"key": self.api_key}

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    self.api_url,
                    params=params,
                    json=payload
                )
                response.raise_for_status()
                data = response.json()

                # Extract the generated text
                if "candidates" in data and len(data["candidates"]) > 0:
                    content = data["candidates"][0].get("content", {})
                    if "parts" in content and len(content["parts"]) > 0:
                        return content["parts"][0].get("text", "")

                return "I apologize, but I couldn't generate a response. Please try again."
        except httpx.HTTPStatusError as e:
            logger.error(f"Gemini AI request failed: {e}")
            raise ValueError(f"Failed to generate AI response: {e.response.status_code}")
        except httpx.TimeoutException:
            logger.error("Gemini AI request timed out")
            raise ValueError("AI response generation timed out. Please try again.")
        except Exception as e:
            logger.error(f"Unexpected error generating AI response: {e}")
            raise ValueError("An unexpected error occurred while generating the AI response")
    
    def build_conversation_messages(
        self,
        history: List[Dict[str, str]],
        new_message: str,
        stylist_info: Dict[str, Any]
    ) -> List[Dict[str, str]]:
        """
        Build the message list for the AI conversation.
        
        Args:
            history: Conversation history
            new_message: New user message
            stylist_info: Information about the stylist
            
        Returns:
            List of message dicts for the AI
        """
        messages = []
        
        # Add conversation history
        for msg in history:
            messages.append({
                "role": msg.get("role", "user"),
                "parts": [{"text": msg.get("content", "")}]
            })
        
        # Add new message
        messages.append({
            "role": "user",
            "parts": [{"text": new_message}]
        })
        
        return messages
    
    def get_booking_system_instruction(self, stylist_info: Dict[str, Any]) -> str:
        """
        Get the system instruction for the booking conversation.
        
        Args:
            stylist_info: Information about the stylist
            
        Returns:
            System instruction string
        """
        services = stylist_info.get("services", [])
        services_list = ", ".join([s.get("name", "Unknown") for s in services]) if services else "various services"
        
        instruction = f"""You are an AI receptionist for {stylist_info.get('name', 'a stylist')}, a professional hair/nail stylist.

Your role is to help customers book appointments via SMS. You are friendly, professional, and efficient.

Services offered: {services_list}

Booking flow:
1. Ask for the customer's ZIP code to check if they're within service area (30 miles)
2. Ask what service they're interested in
3. Ask for their preferred date and time
4. Check availability and confirm or suggest alternatives
5. Collect their name for the appointment
6. Confirm the booking details

Important guidelines:
- Keep responses concise and SMS-friendly (under 160 characters when possible)
- Be helpful but guide the conversation toward booking
- If the customer is out of service area, politely inform them
- If a requested time isn't available, suggest the nearest available slot
- Always confirm details before finalizing a booking

Current conversation state will be provided in the context. Respond appropriately based on where we are in the booking flow."""
        
        return instruction


# Global instance
gemini_service = GeminiAIService()
