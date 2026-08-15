"""
Stripe service for payment processing.
"""
import stripe
import logging
from app.core.config import settings
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)


class StripeService:
    """Service for Stripe payment processing."""
    
    def __init__(self):
        stripe.api_key = settings.STRIPE_PLATFORM_SECRET_KEY
    
    def create_checkout_session(
        self,
        stylist_stripe_account_id: str,
        amount: int,
        currency: str = "usd",
        success_url: Optional[str] = None,
        cancel_url: Optional[str] = None,
        metadata: Optional[Dict[str, str]] = None
    ) -> stripe.checkout.Session:
        """
        Create a Stripe Checkout session for a stylist.

        Args:
            stylist_stripe_account_id: The stylist's Stripe Connect account ID
            amount: Amount in cents
            currency: Currency code (default: usd)
            success_url: URL to redirect to on success
            cancel_url: URL to redirect to on cancel
            metadata: Optional metadata to attach to the session

        Returns:
            Stripe Checkout Session object

        Raises:
            ValueError: If session creation fails
        """
        if not success_url:
            # Use booking page with conversation ID for better UX
            conversation_id = metadata.get("conversation_id") if metadata else None
            if conversation_id:
                success_url = f"{settings.APP_URL}/book/success?conversation_id={conversation_id}"
            else:
                success_url = f"{settings.FRONTEND_URL}/payment/success"
        if not cancel_url:
            cancel_url = f"{settings.FRONTEND_URL}/payment/cancel"
        
        logger.info(f"Creating checkout session with success_url: {success_url}")

        try:
            session = stripe.checkout.Session.create(
                payment_intent_data={
                    "application_fee_amount": int(amount * settings.PLATFORM_FEE_PERCENT),
                    "transfer_data": {
                        "destination": stylist_stripe_account_id
                    }
                },
                line_items=[
                    {
                        "price_data": {
                            "currency": currency,
                            "product_data": {
                                "name": "Appointment Deposit",
                            },
                            "unit_amount": amount,
                        },
                        "quantity": 1,
                    }
                ],
                mode="payment",
                success_url=success_url,
                cancel_url=cancel_url,
                metadata=metadata or {}
            )
            return session
        except stripe.error.StripeError as e:
            logger.error(f"Stripe checkout session creation failed: {e}")
            raise ValueError(f"Failed to create payment session: {str(e)}")
        except Exception as e:
            logger.error(f"Unexpected error creating checkout session: {e}")
            raise ValueError("An unexpected error occurred while creating the payment session")
    
    def verify_webhook_signature(
        self,
        payload: bytes,
        signature: str,
        webhook_secret: str
    ) -> stripe.Event:
        """
        Verify Stripe webhook signature.
        
        Args:
            payload: Raw webhook payload
            signature: Stripe signature header
            webhook_secret: Stripe webhook secret
            
        Returns:
            Verified Stripe Event object
            
        Raises:
            ValueError: If signature verification fails
        """
        try:
            event = stripe.Webhook.construct_event(
                payload, signature, webhook_secret
            )
            return event
        except ValueError as e:
            raise ValueError(f"Invalid payload: {e}")
        except stripe.error.SignatureVerificationError as e:
            raise ValueError(f"Invalid signature: {e}")
    
    def get_payment_intent(self, payment_intent_id: str) -> stripe.PaymentIntent:
        """
        Retrieve a payment intent by ID.
        
        Args:
            payment_intent_id: Stripe Payment Intent ID
            
        Returns:
            Stripe Payment Intent object

        Raises:
            ValueError: If payment intent retrieval fails
        """
        try:
            return stripe.PaymentIntent.retrieve(payment_intent_id)
        except stripe.error.StripeError as e:
            logger.error(f"Stripe payment intent retrieval failed: {e}")
            raise ValueError(f"Failed to retrieve payment intent: {str(e)}")
        except Exception as e:
            logger.error(f"Unexpected error retrieving payment intent: {e}")
            raise ValueError("An unexpected error occurred while retrieving the payment intent")

    def create_refund(
        self,
        payment_intent_id: str,
        amount: Optional[int] = None,
        reason: Optional[str] = None,
        metadata: Optional[Dict[str, str]] = None
    ) -> stripe.Refund:
        """
        Create a refund for a payment intent.

        Args:
            payment_intent_id: Stripe Payment Intent ID to refund
            amount: Amount in cents to refund (if None, refunds full amount)
            reason: Reason for the refund (e.g., 'requested_by_customer', 'duplicate')
            metadata: Optional metadata to attach to the refund

        Returns:
            Stripe Refund object

        Raises:
            ValueError: If refund creation fails
        """
        try:
            refund_params = {
                "payment_intent": payment_intent_id,
            }
            
            if amount is not None:
                refund_params["amount"] = amount
            
            if reason:
                refund_params["reason"] = reason
            
            if metadata:
                refund_params["metadata"] = metadata

            refund = stripe.Refund.create(**refund_params)
            logger.info(f"Created refund {refund.id} for payment intent {payment_intent_id}")
            return refund
            
        except stripe.error.StripeError as e:
            logger.error(f"Stripe refund creation failed: {e}")
            raise ValueError(f"Failed to create refund: {str(e)}")
        except Exception as e:
            logger.error(f"Unexpected error creating refund: {e}")
            raise ValueError("An unexpected error occurred while creating the refund")


# Global instance
stripe_service = StripeService()
