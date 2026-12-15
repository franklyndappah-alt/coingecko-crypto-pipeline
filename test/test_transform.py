from datetime import datetime, timezone

import pandas as pd

from src.transform import transform_prices
from src.validate import CoinPrice

FETCHED_AT = datetime(2026, 12, 8, 9, 0, 0, tzinfo=timezone.utc)
UPDATED_TS = 1_700_000_000        # 2023-11-14 22:13:20 UTC


def make_validated():
    return {
        "bitcoin": CoinPrice(
            usd=50000.0, usd_market_cap=1.0e12,
            usd_24h_change=-2.5, last_updated_at=UPDATED_TS,
        ),
        "ethereum": CoinPrice(
            usd=1500.0, usd_market_cap=1.8e11,
            usd_24h_change=1.2, last_updated_at=UPDATED_TS,
        ),
    }


def test_columns_are_in_the_expected_order():
    df = transform_prices(make_validated(), FETCHED_AT)
    assert list(df.columns) == [
        "coin_id", "price_usd", "market_cap_usd",
        "change_24h_pct", "last_updated_at", "fetched_at",
    ]


def test_one_row_per_coin():
    df = transform_prices(make_validated(), FETCHED_AT)
    assert len(df) == 2
    assert set(df["coin_id"]) == {"bitcoin", "ethereum"}


def test_values_land_in_the_right_columns():
    df = transform_prices(make_validated(), FETCHED_AT)
    btc = df[df["coin_id"] == "bitcoin"].iloc[0]
    assert btc["price_usd"] == 50000.0
    assert btc["market_cap_usd"] == 1.0e12
    assert btc["change_24h_pct"] == -2.5


def test_unix_timestamp_becomes_a_utc_datetime():
    df = transform_prices(make_validated(), FETCHED_AT)
    expected = datetime(2023, 11, 14, 22, 13, 20, tzinfo=timezone.utc)
    assert df.loc[0, "last_updated_at"] == expected
    assert df["last_updated_at"].dt.tz is not None


def test_fetched_at_is_shared_by_every_row():
    df = transform_prices(make_validated(), FETCHED_AT)
    assert (df["fetched_at"] == FETCHED_AT).all()


def test_missing_optional_fields_become_nan():
    validated = make_validated()
    validated["bitcoin"] = CoinPrice(usd=50000.0, last_updated_at=UPDATED_TS)
    df = transform_prices(validated, FETCHED_AT)

    btc = df[df["coin_id"] == "bitcoin"].iloc[0]
    eth = df[df["coin_id"] == "ethereum"].iloc[0]
    assert pd.isna(btc["market_cap_usd"])
    assert pd.isna(btc["change_24h_pct"])
    assert not pd.isna(eth["market_cap_usd"])


def test_empty_input_gives_an_empty_table_with_all_columns():
    df = transform_prices({}, FETCHED_AT)
    assert df.shape == (0, 6)