"""
Django admin registration for the Easy Payment Transaction model.

Provides a rich admin interface for viewing and managing payment
transaction records with filters, search, and inline actions.
"""

from django.contrib import admin
from django.utils.html import format_html

from .models import Transaction


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    """Admin configuration for the Transaction model."""

    # ─── List Display ────────────────────────────────────────────────────────

    list_display = [
        "trx_id",
        "slug",
        "amount_display",
        "currency",
        "method",
        "status_colored",
        "customer_email",
        "webhook_count",
        "created_at",
    ]

    list_display_links = ["trx_id", "slug"]

    # ─── Filters ─────────────────────────────────────────────────────────────

    list_filter = [
        "status",
        "method",
        "currency",
        "created_at",
    ]

    # ─── Search ──────────────────────────────────────────────────────────────

    search_fields = [
        "trx_id",
        "slug",
        "customer_name",
        "customer_email",
        "customer_phone",
    ]

    # ─── Readonly Fields ─────────────────────────────────────────────────────

    readonly_fields = [
        "trx_id",
        "slug",
        "amount",
        "currency",
        "method",
        "customer_name",
        "customer_email",
        "customer_phone",
        "response_data_formatted",
        "webhook_count",
        "created_at",
        "updated_at",
    ]

    # ─── Detail Layout ───────────────────────────────────────────────────────

    fieldsets = (
        (
            "Transaction Info",
            {
                "fields": (
                    "trx_id",
                    "slug",
                    "status",
                    "amount",
                    "currency",
                    "method",
                )
            },
        ),
        (
            "Customer Info",
            {
                "fields": (
                    "customer_name",
                    "customer_email",
                    "customer_phone",
                )
            },
        ),
        (
            "API Response",
            {
                "fields": ("response_data_formatted",),
                "classes": ("collapse",),
            },
        ),
        (
            "Metadata",
            {
                "fields": ("webhook_count", "created_at", "updated_at"),
            },
        ),
    )

    # ─── Custom Display Methods ──────────────────────────────────────────────

    def amount_display(self, obj: Transaction) -> str:
        """Format the amount with currency symbol."""
        return f"{obj.amount:.2f} {obj.currency}"

    amount_display.short_description = "Amount"
    amount_display.admin_order_field = "amount"

    def status_colored(self, obj: Transaction) -> str:
        """Display the status with a color badge."""
        colors = {
            "pending": "#f59e0b",
            "processing": "#3b82f6",
            "paid": "#10b981",
            "failed": "#ef4444",
            "refunded": "#8b5cf6",
            "cancelled": "#6b7280",
        }
        color = colors.get(obj.status, "#6b7280")
        return format_html(
            '<span style="background-color: {}; color: white; padding: 3px 10px; '
            'border-radius: 12px; font-size: 12px; font-weight: 600;">{}</span>',
            color,
            obj.get_status_display(),
        )

    status_colored.short_description = "Status"
    status_colored.admin_order_field = "status"

    def response_data_formatted(self, obj: Transaction) -> str:
        """Display the API response data as formatted JSON."""
        import json

        if not obj.response_data:
            return "—"

        formatted = json.dumps(obj.response_data, indent=2)
        return format_html(
            '<pre style="background: #1a1a2e; color: #e2e8f0; padding: 16px; '
            'border-radius: 8px; overflow-x: auto; max-height: 400px; '
            'font-size: 12px;">{}</pre>',
            formatted,
        )

    response_data_formatted.short_description = "API Response"

    # ─── Permissions ─────────────────────────────────────────────────────────

    def has_add_permission(self, request) -> bool:
        """Prevent manual creation — transactions are created via the API."""
        return False

    def has_delete_permission(self, request, obj=None) -> bool:
        """Prevent deletion for audit integrity."""
        return False
