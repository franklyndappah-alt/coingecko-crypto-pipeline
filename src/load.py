""""
What each part does

get_engine():-	Opens the connection using your .env settings. The password never appears in code.
:fetched_at, :payload :-	Placeholders filled from a dictionary. This also protects against SQL injection, as in Lagos.
CAST(:payload AS JSONB) :-	Postgres receives the JSON text as a proper JSON value, not as plain text
json.dumps(data):-	Turns the Python dictionary back into JSON text
to_records():-	Converts the table to a list of rows, and turns NaN into None. This is the loose end, so a missing market cap becomes a true NULL.
ON CONFLICT (coin_id, last_updated_at) DO NOTHING:-	If that coin and timestamp already exist, skip the row quietly
engine.begin() :-	All-or-nothing: it saves at the end, and rolls back if anything fails
result.rowcount :-	1 if the row went in, 0 if it was skipped. The loop adds these up.
"""
import json
import logging

from sqlalchemy import create_engine, text

from src.config import get_db_url

log = logging.getLogger(__name__)

INSERT_RAW_SQL = text("""
    INSERT INTO staging.raw_prices (fetched_at, payload)
    VALUES (:fetched_at, CAST(:payload AS JSONB))
""")

INSERT_CLEAN_SQL = text("""
    INSERT INTO analytics.crypto_prices
        (coin_id, price_usd, market_cap_usd, change_24h_pct, last_updated_at, fetched_at)
    VALUES
        (:coin_id, :price_usd, :market_cap_usd, :change_24h_pct, :last_updated_at, :fetched_at)
    ON CONFLICT (coin_id, last_updated_at) DO NOTHING
""")


def get_engine():
    """Create the connection to Postgres from the settings in .env."""
    return create_engine(get_db_url())


def to_records(df):
    """Turn a DataFrame into a list of dicts, with NaN replaced by None (SQL NULL)."""
    cleaned = df.astype(object).where(df.notna(), None)
    return cleaned.to_dict(orient="records")


def save_raw(data, fetched_at, engine):
    """Store the untouched API response in staging.raw_prices."""
    with engine.begin() as conn:
        conn.execute(
            INSERT_RAW_SQL,
            {"fetched_at": fetched_at, "payload": json.dumps(data)},
        )
    log.info("Saved raw payload to staging.raw_prices")


def load_clean(df, engine):
    """Insert clean rows into analytics.crypto_prices. Returns how many were new."""
    records = to_records(df)
    inserted = 0
    with engine.begin() as conn:
        for record in records:
            result = conn.execute(INSERT_CLEAN_SQL, record)
            inserted += result.rowcount

    skipped = len(records) - inserted
    log.info("Loaded %d new rows, skipped %d already present", inserted, skipped)
    return inserted
