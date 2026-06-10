"""
Django app configuration for easypayment_django.

Registers the app with Django's application registry and provides
the `ready()` hook for importing signal handlers.
"""

from django.apps import AppConfig


class EasyPaymentConfig(AppConfig):
    """Configuration class for the Easy Payment Django app."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "easypayment_django"
    verbose_name = "Easy Payment Gateway"
    verbose_name_plural = "Easy Payment Gateway"

    def ready(self) -> None:
        """
        Called when the app is fully loaded.

        Imports signal handlers to ensure they are registered
        when Django starts up.
        """
        # Import signal handlers so they are connected on app startup
        import easypayment_django.signals  # noqa: F401
