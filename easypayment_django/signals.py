"""
Django signals for the Easy Payment integration.

Provides signals that are emitted when payment events occur,
allowing other Django apps to react to payment status changes.

Available signals:
  - payment_created   — Emitted when a new payment is created
  - payment_verified  — Emitted when a payment is verified
  - payment_completed — Emitted when a payment status changes to 'paid'
  - payment_failed    — Emitted when a payment status changes to 'failed'
  - payment_refunded  — Emitted when a payment is refunded

Usage::

    from django.dispatch import receiver
    from easypayment_django.signals import payment_completed

    @receiver(payment_completed)
    def on_payment_completed(sender, **kwargs):
        transaction = kwargs['transaction']
        result = kwargs['result']

        # Fulfill the order
        order = Order.objects.get(slug=transaction.slug)
        order.status = 'paid'
        order.save()

        # Send confirmation email
        send_confirmation_email(order)
"""

import django.dispatch

# ─── Signal Definitions ───────────────────────────────────────────────────────

#: Emitted when a new payment is created via the API.
#: Provides: transaction (Transaction), result (dict)
payment_created = django.dispatch.Signal()

#: Emitted when a payment verification is performed.
#: Provides: transaction (Transaction), result (dict)
payment_verified = django.dispatch.Signal()

#: Emitted when a payment status changes to 'paid'.
#: Provides: transaction (Transaction), result (dict)
payment_completed = django.dispatch.Signal()

#: Emitted when a payment status changes to 'failed'.
#: Provides: transaction (Transaction), result (dict)
payment_failed = django.dispatch.Signal()

#: Emitted when a payment is refunded.
#: Provides: transaction (Transaction), result (dict)
payment_refunded = django.dispatch.Signal()
