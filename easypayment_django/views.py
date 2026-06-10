"""
Django views for the Easy Payment integration.

Provides three views:
  1. create_payment  — Handle payment creation from the frontend
  2. payment_callback — Handle customer redirects after payment
  3. webhook         — Receive and process webhook notifications

All views are wired up via easypayment_django.urls.
"""

import json
import logging

from django.http import HttpRequest, JsonResponse
from django.shortcuts import render
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST
from django.utils.decorators import method_decorator

from .client import (
    EasyPaymentClient,
    EasyPaymentError,
    InvalidConfigError,
    PaymentCreationError,
)
from .models import Transaction
from .signals import payment_completed, payment_created, payment_failed

logger = logging.getLogger("easypayment_django")


# ─── Create Payment View ─────────────────────────────────────────────────────


class CreatePaymentView(View):
    """
    Handle payment creation requests.

    Accepts POST with payment details, creates the payment via the API,
    stores the transaction, and returns the result.

    Supports both JSON API requests and form submissions.
    """

    def post(self, request: HttpRequest) -> JsonResponse:
        """
        Process a payment creation request.

        Expected JSON body:
        {
            "slug": "order-12345",
            "amount": 49.99,
            "method": "card",
            "customerName": "Jane Doe",
            "customerEmail": "jane@example.com",
            "customerPhone": "+8801712345678"
        }
        """
        try:
            # ── Parse request data ─────────────────────────────────────────
            content_type = request.content_type

            if content_type and "application/json" in content_type:
                data = json.loads(request.body)
            else:
                data = request.POST.dict()

            # ── Validate required fields ───────────────────────────────────
            required_fields = ["slug", "amount", "method", "customerName", "customerEmail"]
            missing = [f for f in required_fields if not data.get(f)]

            if missing:
                return JsonResponse(
                    {
                        "success": False,
                        "error": f"Missing required fields: {', '.join(missing)}",
                    },
                    status=400,
                )

            # ── Validate amount ────────────────────────────────────────────
            try:
                amount = float(data["amount"])
                if amount <= 0:
                    raise ValueError()
            except (ValueError, TypeError):
                return JsonResponse(
                    {"success": False, "error": "amount must be a positive number."},
                    status=400,
                )

            # ── Create payment via API client ──────────────────────────────
            client = EasyPaymentClient()
            result = client.create_payment(
                slug=data["slug"],
                amount=amount,
                method=data["method"],
                customer_name=data["customerName"],
                customer_email=data["customerEmail"],
                customer_phone=data.get("customerPhone", ""),
            )

            # ── Store transaction record ───────────────────────────────────
            transaction = Transaction.objects.create(
                trx_id=result.get("trxId", ""),
                slug=data["slug"],
                amount=amount,
                currency=result.get("currency", "USD"),
                method=data["method"],
                status=result.get("status", "pending"),
                customer_name=data["customerName"],
                customer_email=data["customerEmail"],
                customer_phone=data.get("customerPhone", ""),
                response_data=result,
            )

            # ── Emit signal ────────────────────────────────────────────────
            payment_created.send(
                sender=Transaction,
                transaction=transaction,
                result=result,
            )

            return JsonResponse(
                {
                    "success": True,
                    "message": "Payment created successfully.",
                    "data": result,
                },
                status=201,
            )

        except (InvalidConfigError, PaymentCreationError) as exc:
            logger.error("[EasyPayment] Payment creation failed: %s", exc.message)
            return JsonResponse(
                {"success": False, "error": exc.message},
                status=exc.status_code or 400,
            )

        except EasyPaymentError as exc:
            logger.error("[EasyPayment] Payment creation error: %s", exc.message)
            return JsonResponse(
                {"success": False, "error": exc.message},
                status=exc.status_code or 500,
            )

        except Exception as exc:
            logger.exception("[EasyPayment] Unexpected error in create_payment")
            return JsonResponse(
                {"success": False, "error": "An unexpected error occurred."},
                status=500,
            )


# ─── Payment Callback View ───────────────────────────────────────────────────


@require_GET
def payment_callback(request: HttpRequest) -> JsonResponse:
    """
    Handle the customer redirect after completing payment.

    Easy Payment redirects the customer here after they complete or
    cancel a payment. This view verifies the transaction status and
    renders an appropriate result page.

    Query parameters:
        trxId — Transaction ID to verify
    """
    trx_id = request.GET.get("trxId", "")

    if not trx_id:
        return JsonResponse(
            {"success": False, "error": "trxId query parameter is required."},
            status=400,
        )

    try:
        # ── Verify payment via API ─────────────────────────────────────────
        client = EasyPaymentClient()
        result = client.verify_payment(trx_id)

        # ── Update local transaction record ────────────────────────────────
        try:
            transaction = Transaction.objects.get(trx_id=trx_id)
            old_status = transaction.status
            transaction.status = result.get("status", transaction.status)
            transaction.response_data = result
            transaction.save(update_fields=["status", "response_data", "updated_at"])

            # ── Emit status-change signals ─────────────────────────────────
            if result.get("status") == "paid" and old_status != "paid":
                payment_completed.send(
                    sender=Transaction,
                    transaction=transaction,
                    result=result,
                )
            elif result.get("status") == "failed" and old_status != "failed":
                payment_failed.send(
                    sender=Transaction,
                    transaction=transaction,
                    result=result,
                )
        except Transaction.DoesNotExist:
            logger.warning(
                "[EasyPayment] Callback for unknown transaction: %s", trx_id
            )

        # ── Render the payment result page ─────────────────────────────────
        if request.headers.get("Accept", "").startswith("text/html"):
            return render(
                request,
                "easypayment/payment.html",
                {
                    "transaction": result,
                    "trx_id": trx_id,
                    "status": result.get("status", "unknown"),
                    "amount": result.get("amount", 0),
                },
            )

        return JsonResponse(
            {
                "success": True,
                "data": result,
            }
        )

    except EasyPaymentError as exc:
        logger.error("[EasyPayment] Callback verification failed: %s", exc.message)
        return JsonResponse(
            {"success": False, "error": exc.message},
            status=exc.status_code or 500,
        )


# ─── Webhook View ─────────────────────────────────────────────────────────────


@csrf_exempt
@require_POST
def webhook(request: HttpRequest) -> JsonResponse:
    """
    Receive and process webhook notifications from Easy Payment.

    Easy Payment sends webhook events when payment statuses change
    (e.g. payment confirmed, refund processed). This view:
      1. Verifies the webhook signature
      2. Parses the event payload
      3. Updates the local transaction record
      4. Emits Django signals
      5. Returns a 200 response to acknowledge receipt

    Headers:
        X-EasyPayment-Signature — HMAC-SHA256 signature of the payload
    """
    try:
        # ── Get raw body and signature ─────────────────────────────────────
        raw_body = request.body.decode("utf-8")
        signature = request.headers.get("X-EasyPayment-Signature", "")

        # ── Verify webhook signature ───────────────────────────────────────
        client = EasyPaymentClient()
        if not client.verify_webhook_signature(raw_body, signature):
            logger.warning("[EasyPayment] Webhook signature verification failed.")
            return JsonResponse(
                {"success": False, "error": "Invalid webhook signature."},
                status=401,
            )

        # ── Parse payload ──────────────────────────────────────────────────
        payload = json.loads(raw_body)

        trx_id = payload.get("trxId", "")
        status = payload.get("status", "unknown")
        event = payload.get("event", "payment.updated")

        if not trx_id:
            return JsonResponse(
                {"success": False, "error": "Invalid webhook payload: missing trxId."},
                status=400,
            )

        # ── Update or create transaction record ────────────────────────────
        try:
            transaction = Transaction.objects.get(trx_id=trx_id)
            old_status = transaction.status
            transaction.status = status
            transaction.response_data = payload
            transaction.webhook_count += 1
            transaction.save(
                update_fields=["status", "response_data", "webhook_count", "updated_at"]
            )

            # ── Emit status-change signals ─────────────────────────────────
            if status == "paid" and old_status != "paid":
                payment_completed.send(
                    sender=Transaction,
                    transaction=transaction,
                    result=payload,
                )
            elif status == "failed" and old_status != "failed":
                payment_failed.send(
                    sender=Transaction,
                    transaction=transaction,
                    result=payload,
                )

        except Transaction.DoesNotExist:
            # Create a new record from webhook data
            customer = payload.get("customer", {})
            transaction = Transaction.objects.create(
                trx_id=trx_id,
                slug=payload.get("slug", ""),
                amount=payload.get("amount", 0),
                currency=payload.get("currency", "USD"),
                method=payload.get("method", "unknown"),
                status=status,
                customer_name=customer.get("name", ""),
                customer_email=customer.get("email", ""),
                customer_phone=customer.get("phone", ""),
                response_data=payload,
                webhook_count=1,
            )

        logger.info(
            "[EasyPayment] Webhook processed: %s for trxId=%s, status=%s",
            event,
            trx_id,
            status,
        )

        return JsonResponse({"success": True, "message": "Webhook processed."})

    except json.JSONDecodeError:
        return JsonResponse(
            {"success": False, "error": "Invalid JSON payload."},
            status=400,
        )

    except Exception:
        logger.exception("[EasyPayment] Webhook processing error")
        return JsonResponse(
            {"success": False, "error": "Internal server error."},
            status=500,
        )
