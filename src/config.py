# What it does:

# All settings live in one file, like DB_URL and INBOX did in Lagos’s run_pipeline.py.
# URL.create(...) builds the connection safely, even if your password contains special characters like @ or #.
# No secret is typed in the file. Everything secret comes from .env.

import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy.engine import URL

# Load .env from the project root (one folder above src/)
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

# --- API settings ---
API_KEY = os.getenv("COINGECKO_API_KEY")
API_URL = "https://api.coingecko.com/api/v3/simple/price"
COINS = ["bitcoin", "ethereum", "tether", "binancecoin", "solana"]
VS_CURRENCY = "usd"


def get_db_url():
    """Build the Postgres connection URL from .env values."""
    return URL.create(
        drivername="postgresql+psycopg2",
        username=os.getenv("POSTGRES_USER"),
        password=os.getenv("POSTGRES_PASSWORD"),
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=int(os.getenv("POSTGRES_PORT", "5433")),
        database=os.getenv("POSTGRES_DB"),
    )


# The settings below are required for the pipeline to run. If any are missing, check your .env file.
# It lists only the names of missing settings, never their values, so no secret can leak into a log.
REQUIRED_SETTINGS = [
    "COINGECKO_API_KEY",
    "POSTGRES_USER",
    "POSTGRES_PASSWORD",
    "POSTGRES_DB",
]


def check_config():
    """Stop early, with a clear message, if a required setting is missing."""
    missing = [name for name in REQUIRED_SETTINGS if not os.getenv(name)]
    if missing:
        raise ValueError(f"Missing settings in .env: {missing}")