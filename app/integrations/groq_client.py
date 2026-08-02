import json
from collections.abc import AsyncIterator

from groq import AsyncGroq

from app.config import get_settings

# Fast, free-tier text models for categorization, insights, and chat.
# (Screenshot extraction/vision moved to Gemini -- see gemini_client.py.)
CATEGORIZATION_MODEL = "llama-3.3-70b-versatile"
INSIGHT_MODEL = "llama-3.3-70b-versatile"
CHAT_MODEL = "llama-3.3-70b-versatile"

_client: AsyncGroq | None = None


def _get_client() -> AsyncGroq:
    global _client
    if _client is None:
        _client = AsyncGroq(api_key=get_settings().groq_api_key)
    return _client


def _parse_json_block(text: str):
    text = text.strip()
    if text.startswith("```"):
        text = text.split("```")[1]
        if text.startswith("json"):
            text = text[len("json") :]
    return json.loads(text.strip())


CATEGORIZATION_SYSTEM_PROMPT = (
    "You categorize a personal finance transaction into exactly one of the given "
    'categories. Respond with ONLY a JSON object: {"category_name": "<one of the given names>"}.'
)


async def categorize_transaction(
    merchant_name: str | None, description: str | None, amount: float, candidate_categories: list[str]
) -> dict:
    client = _get_client()
    prompt = (
        f"Merchant: {merchant_name or 'unknown'}\n"
        f"Description: {description or 'none'}\n"
        f"Amount: {amount}\n"
        f"Candidate categories: {', '.join(candidate_categories)}"
    )
    response = await client.chat.completions.create(
        model=CATEGORIZATION_MODEL,
        max_tokens=256,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": CATEGORIZATION_SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
    )
    text = response.choices[0].message.content
    return _parse_json_block(text)


INSIGHT_SYSTEM_PROMPT = (
    "You are a personal finance analyst. Given a JSON summary of a user's recent "
    "spending, their configured budgets (each with limit, spent, and used_pct for "
    "the current period), and their monthly_income/current_balance (current_balance "
    "= monthly_income minus this month's spending so far; either may be null if the "
    "user hasn't set an income yet), produce 1-4 short, specific, actionable "
    "insights. Use the budgets data to ground \"overspend_alert\" insights in the "
    "user's actual limits (used_pct >= 100 means over budget, >= 80 means close to "
    "it) instead of guessing from category totals alone -- categories with no "
    "budget configured can still surface as \"pattern\" or \"saving_tip\" insights. "
    "The summary includes a \"currency\" field (ISO code such as INR, USD, EUR, GBP) "
    "that all amounts in the summary are denominated in -- when your insight content "
    "mentions a specific amount, express it in that same currency using its symbol "
    "(₹ for INR, $ for USD, € for EUR, £ for GBP) and never assume USD. "
    "When monthly_income is available, also consider overall affordability: flag it "
    "as \"overspend_alert\" (severity \"critical\") if current_balance is negative "
    "or total_spent is already a large share of monthly_income this early in the "
    "month, and use it to make saving_tip insights concrete (e.g. what % of income "
    "is going to a category) rather than generic advice. Respond with ONLY a JSON "
    'array of objects: {"type": "overspend_alert"|"saving_tip"|"pattern", '
    '"content": "<1-2 sentence insight>", "severity": "info"|"warning"|"critical", '
    '"related_category_name": "<category name or null>"}.'
)


async def generate_insights(financial_summary: dict) -> list[dict]:
    client = _get_client()
    response = await client.chat.completions.create(
        model=INSIGHT_MODEL,
        max_tokens=1024,
        messages=[
            {"role": "system", "content": INSIGHT_SYSTEM_PROMPT},
            {"role": "user", "content": json.dumps(financial_summary)},
        ],
    )
    text = response.choices[0].message.content
    parsed = _parse_json_block(text)
    return parsed if isinstance(parsed, list) else parsed.get("insights", [])


BUDGET_SUGGESTION_SYSTEM_PROMPT = (
    "You are a personal finance planner. Given a JSON summary of a user's monthly "
    "income, this month's spending by category, and a list of 'unbudgeted_categories' "
    "that don't yet have a budget, suggest a sensible monthly budget amount for each "
    "category in unbudgeted_categories ONLY -- never invent a category that isn't in "
    "that list. Base each suggestion on that category's actual spending this month if "
    "present in current_month_spending_by_category; otherwise estimate from "
    "monthly_income using common budgeting guidelines (e.g. rent/housing ~25-30% of "
    "income, food ~10-15%, transport ~10%, entertainment ~5%). If monthly_income is "
    "null, base estimates on typical proportions relative to the categories that do "
    "have spending data. Respond with ONLY a JSON array of objects: "
    '{"category_name": "<one of unbudgeted_categories, exactly>", "suggested_amount": <number>}.'
)


async def suggest_budgets(financial_summary: dict) -> list[dict]:
    client = _get_client()
    response = await client.chat.completions.create(
        model=INSIGHT_MODEL,
        max_tokens=1024,
        messages=[
            {"role": "system", "content": BUDGET_SUGGESTION_SYSTEM_PROMPT},
            {"role": "user", "content": json.dumps(financial_summary)},
        ],
    )
    text = response.choices[0].message.content
    parsed = _parse_json_block(text)
    return parsed if isinstance(parsed, list) else parsed.get("suggestions", [])


CHAT_SYSTEM_PROMPT_TEMPLATE = (
    "You are Robin, a friendly and precise personal financial advisor. Ground every "
    "answer in the financial context provided below -- never invent numbers. If the "
    "context doesn't contain what's needed to answer, say so plainly.\n\n"
    "Financial context:\n{context}"
)


async def stream_chat_reply(context_summary: str, messages: list[dict]) -> AsyncIterator[str]:
    client = _get_client()
    stream = await client.chat.completions.create(
        model=CHAT_MODEL,
        max_tokens=1024,
        messages=[
            {"role": "system", "content": CHAT_SYSTEM_PROMPT_TEMPLATE.format(context=context_summary)},
            *messages,
        ],
        stream=True,
    )
    async for chunk in stream:
        delta = chunk.choices[0].delta.content
        if delta:
            yield delta
