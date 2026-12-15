CREATE SCHEMA IF NOT EXISTS staging;
CREATE SCHEMA IF NOT EXISTS analytics;

-- Raw, untouched API responses (like stg_weather in Lagos)
CREATE TABLE IF NOT EXISTS staging.raw_prices (
    id          BIGSERIAL PRIMARY KEY,
    fetched_at  TIMESTAMPTZ NOT NULL,
    payload     JSONB NOT NULL
);

-- Clean, validated rows (like weather_daily in Lagos)
CREATE TABLE IF NOT EXISTS analytics.crypto_prices (
    coin_id          TEXT NOT NULL,
    price_usd        NUMERIC NOT NULL CHECK (price_usd > 0),
    market_cap_usd   NUMERIC,
    change_24h_pct   NUMERIC,
    last_updated_at  TIMESTAMPTZ NOT NULL,
    fetched_at       TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (coin_id, last_updated_at)
);