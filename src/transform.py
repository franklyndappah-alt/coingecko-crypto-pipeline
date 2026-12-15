"""
This stage is responsible for transforming or converting the data from JSON format to a flat table format.
We will use Pandas to convert the JSON data into a DataFrame before we can load it into Postgres SQL.
Also we will change the time format from Unix to UTC format and add a new column called fetched_at to the DataFrame.
"""
from datetime import datetime, timezone

import pandas as pd

COLUMNS = [
    "coin_id",
    "price_usd",
    "market_cap_usd",
    "change_24h_pct",
    "last_updated_at",
    "fetched_at",
]


def transform_prices(validated, fetched_at):
    """Turn validated coin data into a flat table ready for Postgres.

    validated: {coin_id: CoinPrice} returned by validate_prices()
    fetched_at: UTC datetime captured by fetch_prices()
    """
    rows = []
    for coin_id, item in validated.items():
        rows.append({
            "coin_id": coin_id,
            "price_usd": item.usd,
            "market_cap_usd": item.usd_market_cap,
            "change_24h_pct": item.usd_24h_change,
            "last_updated_at": datetime.fromtimestamp(item.last_updated_at, tz=timezone.utc),
            "fetched_at": fetched_at,
        })

    df = pd.DataFrame(rows, columns=COLUMNS)
    df = df.drop_duplicates(subset=["coin_id", "last_updated_at"])
    return df
