import json

from google import genai
from google.genai import types

from app.config import get_settings

# Stable/GA vision model on Gemini's free tier -- used only for reading
# payment screenshots. Kept on a separate provider from Groq specifically
# because Groq's vision models have historically only been offered as
# preview models, which get renamed/removed without notice (see the
# llama-4-scout -> qwen3.6-27b incident this replaced).
# NOTE: gemini-2.5-flash was retired from the API (404) -- moved to the
# current stable generation, 3.5 Flash-Lite.
EXTRACTION_MODEL = "gemini-3.5-flash-lite"

_client: genai.Client | None = None


def _get_client() -> genai.Client:
    global _client
    if _client is None:
        _client = genai.Client(api_key=get_settings().gemini_api_key)
    return _client


def _parse_json_block(text: str):
    text = text.strip()
    if text.startswith("```"):
        text = text.split("```")[1]
        if text.startswith("json"):
            text = text[len("json") :]
    return json.loads(text.strip())


EXTRACTION_SYSTEM_PROMPT = (
    'You extract structured payment data from a screenshot of a payment app '
    '(Google Pay, PhonePe, Paytm, or a bank receipt). Respond with ONLY a JSON '
    'object with keys: merchant_name (string or null), amount (number or null), '
    'date (ISO 8601 datetime string or null), payment_method (string or null), '
    'upi_reference_number (string or null), confidence (one of "high", "medium", "low"). '
    'Read the amount carefully and completely -- payment apps often render the '
    'decimal/paise portion (e.g. ".50") in a smaller font right after the whole '
    'rupee amount; include it in full precision as a plain number with no '
    'currency symbol or thousands separator (e.g. 1234.50, not "₹1,234.50"). '
    'No prose, no markdown fences.'
)


async def extract_payment_screenshot(image_bytes: bytes, media_type: str) -> dict:
    client = _get_client()
    response = await client.aio.models.generate_content(
        model=EXTRACTION_MODEL,
        contents=[
            types.Part.from_bytes(data=image_bytes, mime_type=media_type),
            "Extract the payment details from this screenshot.",
        ],
        config=types.GenerateContentConfig(
            system_instruction=EXTRACTION_SYSTEM_PROMPT,
            response_mime_type="application/json",
        ),
    )
    return _parse_json_block(response.text)
