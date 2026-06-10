"""
easypayment_django — Official Django integration for Easy Payment Gateway.

This package provides:
  - EasyPaymentClient: API client for creating payments, verifying, and refunding
  - Views: create_payment, payment_callback, and webhook handler
  - Models: Transaction model for persisting payment records
  - Signals: payment_created, payment_verified, payment_completed, payment_failed, payment_refunded
  - Middleware: Webhook signature verification middleware
  - Admin: Django admin registration for Transaction model
  - Templates: Ready-to-use payment page template

Quick setup:
  1. Add 'easypayment_django' to INSTALLED_APPS
  2. Set EASYPAYMENT_API_KEY in Django settings
  3. Include the URL patterns in your urls.py
  4. Run migrations

:author: Easy Payment <dev@easypayment.io>
:license: MIT
"""

__version__ = "1.0.0"
__author__ = "Easy Payment"

default_app_config = "easypayment_django.apps.EasyPaymentConfig"
