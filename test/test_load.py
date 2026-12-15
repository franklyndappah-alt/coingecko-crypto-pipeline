import re

import pandas as pd

from src.load import INSERT_CLEAN_SQL, to_records


def make_df():
    stamp = pd.Timestamp("2023-11-14 22:13:20", tz="UTC")
    fetched = pd.Timestamp("2026-12-08 09:00:00", tz="UTC")
    return pd.DataFrame([
        {"coin_id": "bitcoin", "price_usd": 50000.0, "market_cap_usd": 1.0e12,
         "change_24h_pct": -2.5, "last_updated_at": stamp, "fetched_at": fetched},
        {"coin_id": "ethereum", "price_usd": 1500.0, "market_cap_usd": float("nan"),
         "change_24h_pct": float("nan"), "last_updated_at": stamp, "fetched_at": fetched},
    ])


def test_nan_becomes_none_so_postgres_stores_null():
    records = to_records(make_df())
    assert records[1]["market_cap_usd"] is None
    assert records[1]["change_24h_pct"] is None


def test_real_values_are_kept():
    records = to_records(make_df())
    assert records[0]["coin_id"] == "bitcoin"
    assert records[0]["price_usd"] == 50000.0


def test_record_keys_match_the_sql_placeholders():
    placeholders = set(re.findall(r":(\w+)", INSERT_CLEAN_SQL.text))
    record_keys = set(to_records(make_df())[0].keys())
    assert record_keys == placeholders

"""
This test is the clever one. 
It reads the :placeholder names out of our SQL and checks that every one has a matching key in the records. 
If we ever add a column to the table but forget it in the SQL (or the other way round), this test fails immediately, 
instead of failing later in a database error.
"""