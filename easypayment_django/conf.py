"""
Application settings for the Easy Payment Django integration.

Reads all configuration from Django's settings.py under the
``EASYPAYMENT`` dictionary, with sensible defaults for missing keys.

Required settings::

    EASYPAYMENT = {
        'API_KEY': 'ep_live_xxxxx',       # Required
        'BASE_URL': 'https://api.easypayment.io',  # Optional
        'WEBHOOK_SECRET': 'whsec_xxxxx',  # Optional (for webhook verification)
    }

Usage::

    from easypayment_django.conf import get_config

    api_key = get_config('API_KEY')
    base_url = get_config('BASE_URL', 'https://api.easypayment.io')
"""

from django.conf import settings

# ─── Default Values ───────────────────────────────────────────────────────────

DEFAULTS = {
    "API_KEY": "",
    "BASE_URL": "https://api.easypayment.io",
    "CURRENCY": "USD",
    "DEFAULT_METHOD": "card",
    "WEBHOOK_SECRET": "",
    "WEBHOOK_PATH": "/payments/webhook/",
    "VERIFY_WEBHOOK_SIGNATURE": True,
    "TIMEOUT": 30,
    "MAX_RETRIES": 3,
    "RETRY_DELAY": 1,
    "ENABLE_LOGGING": False,
    "LOG_LEVEL": "INFO",
}


def get_config(key: str, default=None):
    """
    Retrieve a configuration value from Django settings.

    Looks up the key in the ``EASYPAYMENT`` dictionary in Django's settings.
    Falls back to the built-in default, then to the provided default argument.

    Args:
        key: Configuration key to look up.
        default: Fallback value if the key is not found anywhere.

    Returns:
        The configuration value.

    Example::

        api_key = get_config('API_KEY')
        timeout = get_config('TIMEOUT', 60)
    """
    easypayment_settings = getattr(settings, "EASYPAYMENT", {})

    if key in easypayment_settings:
        return easypayment_settings[key]

    if key in DEFAULTS:
        return DEFAULTS[key]

    return default
