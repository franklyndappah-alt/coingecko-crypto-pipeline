# Field Decisions

## Source
CoinGecko `/simple/price` endpoint (Demo plan), called hourly.

## Coins tracked
bitcoin, ethereum, tether, binancecoin, solana

## Fields kept

| API field | Column name | Type | Rule |
|---|---|---|---|
| top-level key | coin_id | TEXT | not empty |
| usd | price_usd | NUMERIC | must be greater than 0 |
| usd_market_cap | market_cap_usd | NUMERIC | 0 or more, may be missing |
| usd_24h_change | change_24h_pct | NUMERIC | may be negative, may be missing |
| last_updated_at | last_updated_at | TIMESTAMPTZ | valid, not in the future |
| (added by pipeline) | fetched_at | TIMESTAMPTZ | UTC, set when the API call is made |

## Unique key
PRIMARY KEY (coin_id, last_updated_at)

Reason: if Airflow retries a run, the same coin and the same last_updated_at
come back, so ON CONFLICT DO NOTHING skips the duplicate. fetched_at is not
in the key because it changes on every retry.

## Timestamps
- last_updated_at: when CoinGecko last updated the price.
- fetched_at: when this pipeline requested it.
- Both are stored in UTC to avoid timezone mismatches.

## Decisions
- Optional fields use .get() so a missing value becomes NULL instead of crashing.
- Price and last_updated_at use [...] so a missing value fails loudly.
- fetched_at is captured immediately before the API call, not during transform.