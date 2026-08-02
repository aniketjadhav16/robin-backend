import httpx

FRANKFURTER_BASE_URL = "https://api.frankfurter.app"


async def get_exchange_rate(base_currency: str, target_currency: str) -> float:
    if base_currency.upper() == target_currency.upper():
        return 1.0
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{FRANKFURTER_BASE_URL}/latest",
            params={"from": base_currency.upper(), "to": target_currency.upper()},
        )
        response.raise_for_status()
        data = response.json()
    return data["rates"][target_currency.upper()]


async def convert_amount(amount: float, base_currency: str, target_currency: str) -> float:
    rate = await get_exchange_rate(base_currency, target_currency)
    return round(amount * rate, 2)
