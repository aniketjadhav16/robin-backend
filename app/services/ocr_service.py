import re

from app.config import get_settings
from app.integrations import gemini_client

_PLACEHOLDER_PREFIXES = ("your-", "test-")
_AMOUNT_JUNK = re.compile(r"[^\d.]")


def _looks_like_placeholder_key(key: str) -> bool:
    return not key or key.startswith(_PLACEHOLDER_PREFIXES)


def _normalize_amount(value: object) -> float | None:
    """Gemini is told to return `amount` as a bare number, but vision models
    occasionally echo it back formatted like the screenshot itself (e.g.
    "₹1,234.50") -- strip currency symbols/thousands separators here so a
    stray string doesn't silently fail Pydantic validation downstream and
    make the confirm screen look like it "lost" the amount.
    """
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        cleaned = _AMOUNT_JUNK.sub("", value)
        if not cleaned:
            return None
        try:
            return float(cleaned)
        except ValueError:
            return None
    return None


def _mock_extraction() -> dict:
    """Deterministic stand-in used when no real Gemini API key is configured,
    so the upload -> review flow is testable without burning API credits.
    """
    return {
        "merchant_name": "Sample Merchant",
        "amount": 100.0,
        "date": None,
        "payment_method": "UPI",
        "upi_reference_number": None,
        "confidence": "low",
    }


async def extract_transaction_data(image_bytes: bytes, media_type: str) -> dict:
    settings = get_settings()
    if _looks_like_placeholder_key(settings.gemini_api_key):
        return _mock_extraction()
    extracted = await gemini_client.extract_payment_screenshot(image_bytes, media_type)
    if "amount" in extracted:
        extracted["amount"] = _normalize_amount(extracted["amount"])
    return extracted
