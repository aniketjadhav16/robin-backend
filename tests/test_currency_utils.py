from app.utils.currency_utils import format_amount, round_money


def test_format_amount_inr_uses_rupee_symbol():
    assert format_amount(24850, "INR") == "₹24,850.00"


def test_format_amount_unknown_currency_falls_back_to_code():
    assert format_amount(10, "XYZ") == "XYZ 10.00"


def test_round_money_avoids_float_drift():
    assert round_money(0.1 + 0.2) == 0.3
