import time

import pytest

from src.validate import validate_prices, PayloadValidationError

COINS = ["bitcoin", "ethereum"]


def make_payload():
    """A fresh, valid API response every time it is called."""
    now = int(time.time()) - 60
    return {
        "bitcoin": {
            "usd": 50000.0,
            "usd_market_cap": 1.0e12,
            "usd_24h_change": -2.5,
            "last_updated_at": now,
        },
        "ethereum": {
            "usd": 1500.0,
            "usd_market_cap": 1.8e11,
            "usd_24h_change": 1.2,
            "last_updated_at": now,
        },
    }


def problems_for(payload):
    """Run validation, expect it to fail, and return the list of problems."""
    with pytest.raises(PayloadValidationError) as error:
        validate_prices(payload, expected_coins=COINS)
    return error.value.problems


def test_good_payload_passes():
    validated = validate_prices(make_payload(), expected_coins=COINS)
    assert set(validated.keys()) == {"bitcoin", "ethereum"}
    assert validated["bitcoin"].usd == 50000.0


@pytest.mark.parametrize("bad_payload", [{}, None, [], "not json"])
def test_empty_or_wrong_type_payload_is_rejected(bad_payload):
    problems = problems_for(bad_payload)
    assert any("empty or not a JSON object" in p for p in problems)


def test_missing_coin_is_rejected():
    payload = make_payload()
    del payload["ethereum"]
    problems = problems_for(payload)
    assert any("Missing coins" in p and "ethereum" in p for p in problems)


def test_negative_price_is_rejected():
    payload = make_payload()
    payload["bitcoin"]["usd"] = -5
    problems = problems_for(payload)
    assert any("bitcoin.usd" in p and "greater than 0" in p for p in problems)


def test_zero_price_is_rejected():
    payload = make_payload()
    payload["bitcoin"]["usd"] = 0
    problems = problems_for(payload)
    assert any("bitcoin.usd" in p for p in problems)


def test_missing_price_is_rejected():
    payload = make_payload()
    del payload["ethereum"]["usd"]
    problems = problems_for(payload)
    assert any("ethereum.usd" in p and "Field required" in p for p in problems)


def test_text_price_is_rejected():
    payload = make_payload()
    payload["bitcoin"]["usd"] = "abc"
    problems = problems_for(payload)
    assert any("bitcoin.usd" in p and "valid number" in p for p in problems)


def test_future_timestamp_is_rejected():
    payload = make_payload()
    payload["bitcoin"]["last_updated_at"] = 4102444800   # the year 2100
    problems = problems_for(payload)
    assert any("last_updated_at" in p and "in the future" in p for p in problems)


def test_missing_market_cap_is_allowed():
    payload = make_payload()
    del payload["bitcoin"]["usd_market_cap"]
    validated = validate_prices(payload, expected_coins=COINS)
    assert validated["bitcoin"].usd_market_cap is None


def test_negative_24h_change_is_allowed():
    payload = make_payload()
    payload["bitcoin"]["usd_24h_change"] = -10.5
    validated = validate_prices(payload, expected_coins=COINS)
    assert validated["bitcoin"].usd_24h_change == -10.5


def test_negative_market_cap_is_rejected():
    payload = make_payload()
    payload["bitcoin"]["usd_market_cap"] = -1
    problems = problems_for(payload)
    assert any("bitcoin.usd_market_cap" in p for p in problems)


def test_all_problems_are_reported_together():
    payload = make_payload()
    del payload["ethereum"]
    payload["bitcoin"]["usd"] = -5
    problems = problems_for(payload)
    assert len(problems) == 2

"""
Piece	                        Meaning
make_payload():	Builds a fresh good delivery each time. Because every test gets its own copy, nothing can leak between tests, so no deepcopy is needed.
expected_coins=COINS:	Tests use a small list of two coins, so they don’t depend on your real list in config.py
problems_for(...):	A helper: run validation, expect a failure, hand back the list of problems
pytest.raises(...):	“This code must raise that error. If it doesn’t, the test fails.”
@pytest.mark.parametrize:	Runs the same test four times with four different bad inputs. It counts as 4 tests.
assert any(... in p ...):	At least one problem in the list mentions what I expect
"""