# easypayment-django

> Official Django integration for the **Easy Payment** Gateway — accept payments with a clean API client, ready-made views, signals, and admin.

[![PyPI](https://img.shields.io/pypi/v/easypayment-django.svg)](https://pypi.org/project/easypayment-django/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](./LICENSE)

---

## Features

- 🐍 **EasyPaymentClient** — Pythonic API client with retry logic
- 🎯 **Django Views** — `create_payment`, `payment_callback`, and `webhook` views
- 🗃️ **Transaction Model** — Full-featured model with indexes and choices
- 📡 **Django Signals** — React to payment events in your own code
- 🛡️ **Webhook Middleware** — Automatic HMAC-SHA256 signature verification
- ⚙️ **Django Admin** — Rich admin interface with colored status badges
- 🎨 **Payment Template** — Ready-to-use payment result page
- 📦 **Zero-config defaults** — Works out of the box, customisable when needed

---

## Installation

```bash
pip install easypayment-django
```

---

## Quick Start

### Step 1: Add to INSTALLED_APPS

```python
# settings.py

INSTALLED_APPS = [
    # ... your other apps ...
    'easypayment_django',
]
```

### Step 2: Configure settings

```python
# settings.py

EASYPAYMENT = {
    'API_KEY': 'ep_live_your_api_key_here',
    'BASE_URL': 'https://api.easypayment.io',
    'WEBHOOK_SECRET': 'whsec_your_webhook_secret',
    'TIMEOUT': 30,
    'MAX_RETRIES': 3,
}
```

### Step 3: Add URL patterns

```python
# urls.py

from django.urls import path, include

urlpatterns = [
    # ... other URL patterns ...
    path('payments/', include('easypayment_django.urls')),
]
```

### Step 4: Run migrations

```bash
python manage.py migrate
```

This creates the `easypayment_transactions` table.

---

## Using the API Client

```python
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
print(result['trxId'])   # "EP-TRX-abc123"
print(result['status'])  # "pending"

# Verify a payment
verification = client.verify_payment('EP-TRX-abc123')
if verification['status'] == 'paid':
    print("Payment confirmed!")

# Refund a payment
refund = client.refund_payment('EP-TRX-abc123')
print(refund['status'])  # "refunded"
```

---

## Using Django Signals

Connect to payment signals to trigger custom logic:

```python
# your_app/signals.py

from django.dispatch import receiver
from easypayment_django.signals import payment_completed, payment_failed

@receiver(payment_completed)
def on_payment_completed(sender, **kwargs):
    """Fulfil the order when payment is confirmed."""
    transaction = kwargs['transaction']
    result = kwargs['result']

    # Update your order model
    from myapp.models import Order
    order = Order.objects.get(slug=transaction.slug)
    order.status = 'paid'
    order.paid_at = result.get('paidAt')
    order.save()

    # Send confirmation email
    from myapp.emails import send_confirmation
    send_confirmation(order)

@receiver(payment_failed)
def on_payment_failed(sender, **kwargs):
    """Handle failed payments."""
    transaction = kwargs['transaction']
    # Notify the customer, log the failure, etc.
```

**Available signals:**

| Signal | Triggered When |
|--------|---------------|
| `payment_created` | A new payment is created |
| `payment_verified` | A payment verification is performed |
| `payment_completed` | Payment status changes to 'paid' |
| `payment_failed` | Payment status changes to 'failed' |
| `payment_refunded` | A payment is refunded |

---

## Views

### POST `/payments/create/`

Create a new payment. Supports both JSON API and form submissions.

**JSON body:**
```json
{
    "slug": "order-12345",
    "amount": 49.99,
    "method": "card",
    "customerName": "Jane Doe",
    "customerEmail": "jane@example.com",
    "customerPhone": "+8801712345678"
}
```

**Response:**
```json
{
    "success": true,
    "message": "Payment created successfully.",
    "data": {
        "trxId": "EP-TRX-abc123",
        "status": "pending",
        "checkoutUrl": "https://checkout.easypayment.io/abc123"
    }
}
```

### GET `/payments/callback/?trxId=EP-TRX-abc123`

Customer redirect after payment. Verifies the transaction and renders a result page.

### POST `/payments/webhook/`

Webhook endpoint for Easy Payment notifications. Automatically:
1. Verifies the HMAC-SHA256 signature
2. Parses the event payload
3. Updates the transaction record
4. Emits Django signals

---

## Webhook Middleware (Optional)

Add the middleware to verify webhook signatures at the middleware layer:

```python
# settings.py

MIDDLEWARE = [
    # ... other middleware ...
    'easypayment_django.middleware.EasyPaymentWebhookMiddleware',
]
```

The middleware intercepts POST requests to the webhook path and verifies signatures before the view executes.

---

## Django Admin

The Transaction model is automatically registered with a rich admin interface:

- Colored status badges
- Search by trx_id, slug, customer email
- Filter by status, method, currency
- Collapsible API response viewer
- Read-only for audit integrity

---

## Using the Transaction Model

```python
from easypayment_django.models import Transaction

# Query transactions
paid = Transaction.objects.filter(status=Transaction.Status.PAID)
by_email = Transaction.objects.filter(customer_email='jane@example.com')

# Check properties
tx = Transaction.objects.get(trx_id='EP-TRX-abc123')
if tx.is_paid:
    print("Order is paid!")
if tx.is_refundable:
    print("Can be refunded")
```

---

## Custom Views

Override the built-in views to add custom logic:

```python
# your_app/views.py

from easypayment_django.views import CreatePaymentView

class CustomPaymentView(CreatePaymentView):
    def post(self, request):
        # Add your own authorization
        if not request.user.is_authenticated:
            return JsonResponse({'error': 'Login required'}, status=401)

        # Call parent to execute standard payment flow
        return super().post(request)
```

---

## Configuration Reference

All settings go under the `EASYPAYMENT` dictionary in `settings.py`:

| Key | Default | Description |
|-----|---------|-------------|
| `API_KEY` | `''` | **Required.** Your Easy Payment API key |
| `BASE_URL` | `'https://api.easypayment.io'` | API base URL |
| `CURRENCY` | `'USD'` | Default currency code |
| `DEFAULT_METHOD` | `'card'` | Default payment method |
| `WEBHOOK_SECRET` | `''` | HMAC secret for webhook verification |
| `WEBHOOK_PATH` | `'/payments/webhook/'` | URL path the middleware intercepts |
| `VERIFY_WEBHOOK_SIGNATURE` | `True` | Enable/disable signature verification |
| `TIMEOUT` | `30` | HTTP request timeout (seconds) |
| `MAX_RETRIES` | `3` | Maximum retry attempts |
| `RETRY_DELAY` | `1` | Seconds between retries |
| `ENABLE_LOGGING` | `False` | Enable request/response logging |
| `LOG_LEVEL` | `'INFO'` | Logging threshold |

---

## Sandbox Testing

```python
EASYPAYMENT = {
    'API_KEY': 'ep_test_your_sandbox_key',
    'BASE_URL': 'https://sandbox-api.easypayment.io',
    'VERIFY_WEBHOOK_SIGNATURE': False,  # Only in development!
}
```

---

## Requirements

- Python ≥ 3.9
- Django ≥ 4.0
- requests ≥ 2.28

---

## Support

- 📧 Email: dev@easypayment.io
- 📖 Docs: https://docs.easypayment.io/django
- 🐛 Issues: https://github.com/easypayment/django-package/issues

---

## License

MIT © [Easy Payment](./LICENSE)
