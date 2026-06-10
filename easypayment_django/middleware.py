"""
Webhook verification middleware for the Easy Payment Django integration.

This middleware intercepts incoming POST requests to the webhook endpoint
and verifies the HMAC-SHA256 signature before the view is called.

If the signature is invalid, the middleware returns a 401 response
immediately, preventing the view from executing.

Add to your MIDDLEWARE setting::

    MIDDLEWARE = [
        # ... other middleware ...
        'easypayment_django.middleware.EasyPaymentWebhookMiddleware',
    ]

Configuration::

    EASYPAYMENT = {
        # ...
        'WEBHOOK_PATH': '/payments/webhook/',   # URL path to intercept
        'WEBHOOK_SECRET': 'whsec_xxxxx',        # Secret for HMAC verification
        'VERIFY_WEBHOOK_SIGNATURE': True,        # Set False to skip (dev only!)
    }
"""

import hashlib
import hmac
import json
import logging

from django.conf import settings
from django.http import JsonResponse
from django.utils.deprecation import MiddlewareMixin

logger = logging.getLogger("easypayment_django")


class EasyPaymentWebhookMiddleware(MiddlewareMixin):
    """
    Middleware to verify Easy Payment webhook signatures.

    Intercepts requests matching the configured webhook path and validates
    the HMAC-SHA256 signature before allowing the request to proceed.
    """

    # ─── Default Configuration ───────────────────────────────────────────────

    DEFAULT_WEBHOOK_PATH = "/payments/webhook/"

    def __init__(self, get_response=None):
        """
        Initialise the middleware.

        Args:
            get_response: The next middleware or view in the chain.
        """
        super().__init__(get_response)
        self.config = getattr(settings, "EASYPAYMENT", {})

    def process_request(self, request):
        """
        Process incoming requests to verify webhook signatures.

        Only POST requests to the webhook path are intercepted.
        All other requests pass through unchanged.

        Args:
            request: The incoming HTTP request.

        Returns:
            None to continue processing, or a JsonResponse on failure.
        """
        # ── Only intercept POST requests to the webhook path ───────────────
        webhook_path = self.config.get("WEBHOOK_PATH", self.DEFAULT_WEBHOOK_PATH)

        if request.method != "POST":
            return None

        if not request.path.endswith(webhook_path.rstrip("/")):
            return None

        # ── Check if signature verification is enabled ─────────────────────
        if not self.config.get("VERIFY_WEBHOOK_SIGNATURE", True):
            logger.debug("[EasyPayment] Webhook signature verification disabled.")
            return None

        # ── Get the signature from the header ──────────────────────────────
        signature = request.headers.get("X-EasyPayment-Signature", "")

        if not signature:
            logger.warning(
                "[EasyPayment] Webhook missing X-EasyPayment-Signature header."
            )
            return JsonResponse(
                {"success": False, "error": "Missing webhook signature."},
                status=401,
            )

        # ── Verify the signature ───────────────────────────────────────────
        webhook_secret = self.config.get("WEBHOOK_SECRET", "")

        if not webhook_secret:
            logger.warning(
                "[EasyPayment] WEBHOOK_SECRET not configured — skipping verification."
            )
            return None

        raw_body = request.body
        computed = hmac.new(
            webhook_secret.encode("utf-8"),
            raw_body,
            hashlib.sha256,
        ).hexdigest()

        if not hmac.compare_digest(computed, signature):
            logger.warning("[EasyPayment] Webhook signature verification failed.")
            return JsonResponse(
                {"success": False, "error": "Invalid webhook signature."},
                status=401,
            )

        logger.debug("[EasyPayment] Webhook signature verified successfully.")
        return None
