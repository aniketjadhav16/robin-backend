from datetime import date

from app.utils.date_utils import month_bounds, period_bounds


def test_month_bounds_mid_month():
    start, end = month_bounds(date(2026, 7, 15))
    assert start == date(2026, 7, 1)
    assert end == date(2026, 7, 31)


def test_month_bounds_december_rolls_into_next_year():
    start, end = month_bounds(date(2026, 12, 10))
    assert start == date(2026, 12, 1)
    assert end == date(2026, 12, 31)


def test_period_bounds_monthly_uses_calendar_month():
    start, end = period_bounds("monthly", date(2026, 1, 5), reference=date(2026, 7, 20))
    assert start == date(2026, 7, 1)
    assert end == date(2026, 7, 31)


def test_period_bounds_weekly_cycles_every_seven_days():
    budget_start = date(2026, 7, 1)  # Wednesday
    start, end = period_bounds("weekly", budget_start, reference=date(2026, 7, 20))
    assert (start - budget_start).days % 7 == 0
    assert (end - start).days == 6
    assert start <= date(2026, 7, 20) <= end


def test_period_bounds_rejects_unknown_period():
    import pytest

    with pytest.raises(ValueError):
        period_bounds("yearly", date(2026, 1, 1))
