"""
What it does:

It is our notebook’s API cell as a function, taking the coin list and timeout as parameters.
Fetch only fetches. It doesn’t validate or clean anything.
fetched_at is captured right before the request, as we decided.
It fails immediately if the key is missing. Your “breaking it” test showed CoinGecko silently accepts a missing key, so we check it ourselves.
It returns both the data and fetched_at, so later steps don’t invent their own timestamp.
raise_for_status() turns HTTP errors into exceptions, as in Lagos’s download.py.

"""


import logging
from datetime import datetime, timezone

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from src.config import API_KEY, API_URL, COINS, VS_CURRENCY

log = logging.getLogger(__name__)


def build_session():
    """A requests session that retries temporary failures, waiting longer each time."""
    retry = Retry(
        total=3,
        backoff_factor=2,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
        respect_retry_after_header=True,
        raise_on_status=False,
    )
    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=retry))
    return session


def fetch_prices(coins=COINS, timeout=30):
    """Call CoinGecko and return (data, fetched_at).

    fetched_at is captured just before the request, in UTC.
    """
    if not API_KEY:
        raise ValueError("COINGECKO_API_KEY is missing. Check your .env file.")

    params = {
        "ids": ",".join(coins),
        "vs_currencies": VS_CURRENCY,
        "include_market_cap": "true",
        "include_24hr_change": "true",
        "include_last_updated_at": "true",
    }
    headers = {"x-cg-demo-api-key": API_KEY}

    session = build_session()
    fetched_at = datetime.now(timezone.utc)
    response = session.get(API_URL, params=params, headers=headers, timeout=timeout)
    response.raise_for_status()

    data = response.json()
    log.info("Fetched %d coins from CoinGecko", len(data))
    return data, fetched_at