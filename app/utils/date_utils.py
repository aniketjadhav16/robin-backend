from datetime import date, datetime, timedelta, timezone


def month_bounds(for_date: date) -> tuple[date, date]:
    start = for_date.replace(day=1)
    if start.month == 12:
        next_month = start.replace(year=start.year + 1, month=1)
    else:
        next_month = start.replace(month=start.month + 1)
    return start, next_month - timedelta(days=1)


def period_bounds(period: str, start_date: date, reference: date | None = None) -> tuple[date, date]:
    """Bounds of the budget cycle (weekly/monthly) that contains `reference`."""
    reference = reference or date.today()
    if period == "monthly":
        anchor = reference if reference >= start_date else start_date
        return month_bounds(anchor)
    if period == "weekly":
        days_elapsed = max((reference - start_date).days, 0)
        cycle_start = start_date + timedelta(days=7 * (days_elapsed // 7))
        return cycle_start, cycle_start + timedelta(days=6)
    raise ValueError(f"Unknown period: {period}")


def to_naive_utc(value: datetime | None) -> datetime | None:
    """Every timestamp column in this schema is TIMESTAMP WITHOUT TIME ZONE,
    but clients send ISO strings with a "Z"/offset (e.g. new Date().toISOString()
    on mobile), which Pydantic parses into a timezone-aware datetime -- asyncpg
    then refuses to bind that against a naive column. Normalize to naive UTC
    at the boundary instead of the column type, since that's the actual
    storage convention already in use everywhere else in this schema.
    """
    if value is None or value.tzinfo is None:
        return value
    return value.astimezone(timezone.utc).replace(tzinfo=None)
