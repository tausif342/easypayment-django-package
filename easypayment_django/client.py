"""
Easy Payment API Client for Django.

Provides a clean, Pythonic interface for interacting with the Easy Payment
Gateway API. Supports payment creation, verification, and refunds with
automatic retry logic and proper error handling.

Usage::

    from easypayment_django.client import EasyPaymentClient

    client = EasyPaymentClient()

    # Create a payment
    result = client.create_payment(
        slug='order-12345',
        amount=49.99,
        method='card',
        customer_name='Jane Doe',
        customer_email='jane@example.com',
        customer_phone='+8801712345678',
    )

    # Verify a payment
    verification = client.verify_payment('EP-TRX-abc123')

    # Refund a payment
    refund = client.refund_payment('EP-TRX-abc123')
"""

import logging
from typing import Any, Dict, Optional

import requests
from django.conf import settings

logger = logging.getLogger("easypayment_django")


class EasyPaymentError(Exception):
    """Base exception for all Easy Payment SDK errors."""

    def __init__(self, message: str, status_code: Optional[int] = None):
        self.message = message
        self.status_code = status_code
        super().__init__(self.message)


class PaymentCreationError(EasyPaymentError):
    """Raised when payment creation fails."""
    pass


class PaymentVerificationError(EasyPaymentError):
    """Raised when payment verification fails."""
    pass


class PaymentRefundError(EasyPaymentError):
    """Raised when a refund request fails."""
    pass


class NetworkError(EasyPaymentError):
    """Raised when a network request fails entirely."""
    pass


class InvalidConfigError(EasyPaymentError):
    """Raised when the SDK is misconfigured."""
    pass


class EasyPaymentClient:
    """
    API client for the Easy Payment Gateway.

    Reads configuration from Django settings and provides methods for
    payment creation, verification, and refunds.

    Configuration (add to settings.py)::

        EASYPAYMENT = {
            'API_KEY': 'ep_live_xxxxx',
            'BASE_URL': 'https://api.easypayment.io',
            'TIMEOUT': 30,
            'MAX_RETRIES': 3,
            'RETRY_DELAY': 1,
        }
    """

    # ─── Default Settings ────────────────────────────────────────────────────

    DEFAULT_BASE_URL = "https://api.easypayment.io"
    DEFAULT_TIMEOUT = 30
    DEFAULT_MAX_RETRIES = 3
    DEFAULT_RETRY_DELAY = 1

    def __init__(self) -> None:
        """Initialise the client with settings from Django configuration."""
        config = getattr(settings, "EASYPAYMENT", {})

        self.api_key: str = config.get("API_KEY", "")
        self.base_url: str = config.get("BASE_URL", self.DEFAULT_BASE_URL)
        self.timeout: int = config.get("TIMEOUT", self.DEFAULT_TIMEOUT)
        self.max_retries: int = config.get("MAX_RETRIES", self.DEFAULT_MAX_RETRIES)
        self.retry_delay: int = config.get("RETRY_DELAY", self.DEFAULT_RETRY_DELAY)

        # ── Validate API key ──────────────────────────────────────────────
        if not self.api_key:
            raise InvalidConfigError(
                "EASYPAYMENT['API_KEY'] is required. "
                "Add it to your Django settings.py."
            )

        if not self.api_key.startswith("ep_"):
            raise InvalidConfigError(
                'Invalid API key format. Easy Payment API keys start with "ep_".'
            )

        # ── Default headers ───────────────────────────────────────────────
        self._headers: Dict[str, str] = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "X-API-Key": self.api_key,
        }

    # ─── Create Payment ──────────────────────────────────────────────────────

    def create_payment(
        self,
        slug: str,
        amount: float,
        method: str = "card",
        customer_name: str = "",
        customer_email: str = "",
        customer_phone: str = "",
    ) -> Dict[str, Any]:
        """
        Create a new payment through the Easy Payment Gateway.

        Maps to: POST /api/pay/create

        Args:
            slug: Unique order/payment reference.
            amount: Payment amount (must be > 0).
            method: Payment method ('card', 'mobile_banking', 'bank_transfer',
                    'crypto', 'wallet').
            customer_name: Customer full name.
            customer_email: Customer email address.
            customer_phone: Customer phone number.

        Returns:
            Dictionary containing the payment response from the gateway.

        Raises:
            InvalidConfigError: If required parameters are missing.
            PaymentCreationError: If the gateway rejects the request.
            NetworkError: If a network failure occurs.

        Example::

            result = client.create_payment(
                slug='order-12345',
                amount=49.99,
                method='card',
                customer_name='Jane Doe',
                customer_email='jane@example.com',
                customer_phone='+8801712345678',
            )
            print(result['trxId'])  # "EP-TRX-abc123"
        """
        # ── Validate required parameters ──────────────────────────────────
        if not slug:
            raise InvalidConfigError("slug is required and cannot be empty.")
        if amount <= 0:
            raise InvalidConfigError("amount must be greater than zero.")
        if not customer_name or not customer_email:
            raise InvalidConfigError("customer_name and customer_email are required.")

        payload: Dict[str, Any] = {
            "slug": slug,
            "amount": amount,
            "method": method,
            "customerName": customer_name,
            "customerEmail": customer_email,
            "customerPhone": customer_phone,
        }

        return self._send_request("POST", "/api/pay/create", payload)

    # ─── Verify Payment ──────────────────────────────────────────────────────

    def verify_payment(self, trx_id: str) -> Dict[str, Any]:
        """
        Verify the status of an existing payment.

        Maps to: GET /api/pay/verify/{trxId}

        Args:
            trx_id: Transaction ID returned by create_payment().

        Returns:
            Dictionary containing the verification response.

        Raises:
            InvalidConfigError: If trx_id is empty.
            PaymentVerificationError: If verification fails.
            NetworkError: If a network failure occurs.

        Example::

            verification = client.verify_payment('EP-TRX-abc123')
            if verification['status'] == 'paid':
                print("Payment confirmed!")
        """
        if not trx_id:
            raise InvalidConfigError("trx_id is required for verification.")

        from urllib.parse import quote

        encoded_trx_id = quote(trx_id, safe="")
        return self._send_request("GET", f"/api/pay/verify/{encoded_trx_id}")

    # ─── Refund Payment ──────────────────────────────────────────────────────

    def refund_payment(self, trx_id: str) -> Dict[str, Any]:
        """
        Request a refund for an existing payment.

        Maps to: POST /api/pay/refund

        Args:
            trx_id: Transaction ID to refund.

        Returns:
            Dictionary containing the refund response.

        Raises:
            InvalidConfigError: If trx_id is empty.
            PaymentRefundError: If the refund request fails.
            NetworkError: If a network failure occurs.

        Example::

            refund = client.refund_payment('EP-TRX-abc123')
            print(refund['status'])  # "refunded" or "pending"
        """
        if not trx_id:
            raise InvalidConfigError("trx_id is required for refund.")

        payload: Dict[str, Any] = {"trxId": trx_id}
        return self._send_request("POST", "/api/pay/refund", payload)

    # ─── Webhook Signature Verification ──────────────────────────────────────

    def verify_webhook_signature(self, payload: str, signature: str) -> bool:
        """
        Verify the HMAC-SHA256 signature of an incoming webhook.

        Args:
            payload: Raw request body as a string.
            signature: Signature from the X-EasyPayment-Signature header.

        Returns:
            True if the signature is valid, False otherwise.
        """
        import hmac
        import hashlib

        config = getattr(settings, "EASYPAYMENT", {})
        webhook_secret = config.get("WEBHOOK_SECRET", "")

        if not webhook_secret:
            logger.warning(
                "Webhook secret not configured — skipping signature verification."
            )
            return True

        computed = hmac.new(
            webhook_secret.encode("utf-8"),
            payload.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

        return hmac.compare_digest(computed, signature)

    # ─── Private Helpers ─────────────────────────────────────────────────────

    def _send_request(
        self,
        method: str,
        path: str,
        body: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Send an HTTP request to the Easy Payment API with retry logic.

        Args:
            method: HTTP method ('GET' or 'POST').
            path: API endpoint path (e.g. '/api/pay/create').
            body: Request body (for POST requests).

        Returns:
            Decoded JSON response as a dictionary.

        Raises:
            EasyPaymentError: On API or network errors after all retries.
        """
        url = f"{self.base_url.rstrip('/')}{path}"
        last_error: Optional[Exception] = None

        for attempt in range(1, self.max_retries + 1):
            try:
                kwargs: Dict[str, Any] = {
                    "headers": self._headers,
                    "timeout": self.timeout,
                }

                if body and method == "POST":
                    kwargs["json"] = body

                response = requests.request(method, url, **kwargs)

                # ── Log if enabled ─────────────────────────────────────────
                logger.debug(
                    "[EasyPayment] %s %s → %d | Attempt %d/%d",
                    method,
                    path,
                    response.status_code,
                    attempt,
                    self.max_retries,
                )

                # ── Handle error responses ─────────────────────────────────
                if response.status_code >= 400:
                    error_data = {}
                    try:
                        error_data = response.json()
                    except ValueError:
                        pass

                    error_message = error_data.get(
                        "message", f"API error (HTTP {response.status_code})"
                    )

                    # Don't retry client errors (except 429)
                    if (
                        400 <= response.status_code < 500
                        and response.status_code != 429
                    ):
                        if path.startswith("/api/pay/create"):
                            raise PaymentCreationError(
                                error_message, response.status_code
                            )
                        elif "/verify" in path:
                            raise PaymentVerificationError(
                                error_message, response.status_code
                            )
                        elif "/refund" in path:
                            raise PaymentRefundError(
                                error_message, response.status_code
                            )
                        raise EasyPaymentError(error_message, response.status_code)

                    last_error = EasyPaymentError(error_message, response.status_code)

                else:
                    return response.json()

            except requests.RequestException as exc:
                last_error = NetworkError(f"Network error: {exc}")

            # ── Retry delay ────────────────────────────────────────────────
            if attempt < self.max_retries:
                import time

                time.sleep(self.retry_delay)

        # All retries exhausted
        if last_error:
            raise last_error

        raise NetworkError("Unknown error occurred during API request.")
