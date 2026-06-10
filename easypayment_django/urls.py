"""
URL patterns for the Easy Payment Django integration.

Include these URLs in your project's urls.py::

    from django.urls import path, include

    urlpatterns = [
        # ... other URL patterns ...
        path('payments/', include('easypayment_django.urls')),
    ]

This registers the following endpoints:
  - POST /payments/create/    → Create a payment
  - GET  /payments/callback/  → Customer redirect after payment
  - POST /payments/webhook/   → Webhook notifications from Easy Payment
"""

from django.urls import path

from . import views

app_name = "easypayment"

urlpatterns = [
    # Create a new payment
    path("create/", views.CreatePaymentView.as_view(), name="create_payment"),
    # Customer redirect after completing payment
    path("callback/", views.payment_callback, name="payment_callback"),
    # Webhook endpoint for Easy Payment notifications
    path("webhook/", views.webhook, name="webhook"),
]
