"""
Piece	Purpose
class CoinPrice(BaseModel):	Describes what one valid coin entry looks like
Field(gt=0):	Price must be greater than 0
Optional[float] = None:	Market cap and 24h change may be missing, which becomes None (stored as NULL later)
usd and last_updated_at have no default	They are required.: A missing one is an error.
not_in_future:	Your timeliness check from Lagos, with a 5-minute tolerance for clock differences
missing = [...]:	The check that catches the empty-{} problem from Step 7
PayloadValidationError	A custom error that lists every problem at once, not just the first
"""

import logging
from datetime import datetime, timezone
from typing import Optional

from pydantic import BaseModel, Field, ValidationError, field_validator

from src.config import COINS

log = logging.getLogger(__name__)


class CoinPrice(BaseModel):
    """The rules for one coin's entry in the API response."""

    usd: float = Field(gt=0)                              # price must be above 0
    usd_market_cap: Optional[float] = Field(default=None, ge=0)
    usd_24h_change: Optional[float] = None                # can be negative
    last_updated_at: int = Field(gt=0)                    # Unix timestamp

    @field_validator("last_updated_at")
    @classmethod
    def not_in_future(cls, value):
        now = datetime.now(timezone.utc).timestamp()
        if value > now + 300:                             # 5 minutes of clock tolerance
            raise ValueError("timestamp is in the future")
        return value


class PayloadValidationError(Exception):
    """Raised when the API response fails any check. Lists every problem found."""

    def __init__(self, problems):
        self.problems = problems
        super().__init__("; ".join(problems))


def validate_prices(data, expected_coins=COINS):
    """Check the whole API response. Returns {coin_id: CoinPrice} or raises."""
    if not isinstance(data, dict) or not data:
        raise PayloadValidationError(["Payload is empty or not a JSON object"])

    problems = []

    missing = [coin for coin in expected_coins if coin not in data]
    if missing:
        problems.append(f"Missing coins: {missing}")

    validated = {}
    for coin_id in expected_coins:
        if coin_id not in data:
            continue
        try:
            validated[coin_id] = CoinPrice.model_validate(data[coin_id])
        except ValidationError as error:
            for item in error.errors():
                field = ".".join(str(part) for part in item["loc"]) or "(entry)"
                problems.append(f"{coin_id}.{field}: {item['msg']}")

    if problems:
        log.warning("Validation failed: %s", problems)
        raise PayloadValidationError(problems)

    log.info("Validation passed for %d coins", len(validated))
    return validated
