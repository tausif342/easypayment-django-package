"""
Django models for the Easy Payment integration.

Provides the Transaction model for persisting payment records
in the database.
"""

from django.db import models
from django.utils import timezone


class Transaction(models.Model):
    """
    Stores a payment transaction record from the Easy Payment Gateway.

    Each record tracks the transaction ID, amount, status, customer info,
    and the full API response for audit purposes.
    """

    # ─── Payment Status Choices ──────────────────────────────────────────────

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PROCESSING = "processing", "Processing"
        PAID = "paid", "Paid"
        FAILED = "failed", "Failed"
        REFUNDED = "refunded", "Refunded"
        CANCELLED = "cancelled", "Cancelled"

    # ─── Payment Method Choices ──────────────────────────────────────────────

    class Method(models.TextChoices):
        CARD = "card", "Card"
        MOBILE_BANKING = "mobile_banking", "Mobile Banking"
        BANK_TRANSFER = "bank_transfer", "Bank Transfer"
        CRYPTO = "crypto", "Cryptocurrency"
        WALLET = "wallet", "Wallet"

    # ─── Fields ──────────────────────────────────────────────────────────────

    trx_id = models.CharField(
        max_length=100,
        db_index=True,
        unique=True,
        help_text="Unique transaction ID assigned by the Easy Payment Gateway.",
    )

    slug = models.CharField(
        max_length=255,
        db_index=True,
        blank=True,
        default="",
        help_text="Your order/payment reference (e.g. order ID).",
    )

    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        help_text="Payment amount.",
    )

    currency = models.CharField(
        max_length=3,
        default="USD",
        help_text="ISO 4217 currency code.",
    )

    method = models.CharField(
        max_length=50,
        choices=Method.choices,
        default=Method.CARD,
        help_text="Payment method used.",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
        help_text="Current payment status.",
    )

    customer_name = models.CharField(
        max_length=255,
        blank=True,
        default="",
        help_text="Customer full name.",
    )

    customer_email = models.EmailField(
        db_index=True,
        blank=True,
        default="",
        help_text="Customer email address.",
    )

    customer_phone = models.CharField(
        max_length=20,
        blank=True,
        default="",
        help_text="Customer phone number.",
    )

    response_data = models.JSONField(
        default=dict,
        blank=True,
        help_text="Full API response data for audit purposes.",
    )

    webhook_count = models.PositiveIntegerField(
        default=0,
        help_text="Number of webhook notifications received for this transaction.",
    )

    # ─── Timestamps ──────────────────────────────────────────────────────────

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
        help_text="When this record was created.",
    )

    updated_at = models.DateTimeField(
        auto_now=True,
        help_text="When this record was last updated.",
    )

    # ─── Meta ────────────────────────────────────────────────────────────────

    class Meta:
        db_table = "easypayment_transactions"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "-created_at"], name="idx_status_created"),
            models.Index(fields=["customer_email", "-created_at"], name="idx_email_created"),
        ]
        verbose_name = "Transaction"
        verbose_name_plural = "Transactions"

    # ─── String Representation ───────────────────────────────────────────────

    def __str__(self) -> str:
        return f"{self.trx_id} — {self.status} — {self.amount} {self.currency}"

    # ─── Properties ──────────────────────────────────────────────────────────

    @property
    def is_paid(self) -> bool:
        """Check if the payment has been completed."""
        return self.status == self.Status.PAID

    @property
    def is_refundable(self) -> bool:
        """Check if the payment is eligible for a refund."""
        return self.status == self.Status.PAID
