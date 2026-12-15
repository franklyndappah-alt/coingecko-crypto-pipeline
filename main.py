# main.py is the manager. It does no data work itself and only calls our four modules in order
# fetch → save_raw → validate → transform → load_clean
# It also adds the things a scheduler needs: a log file, and an exit code that says whether the run succeeded

import logging
import sys
from pathlib import Path

from logging.handlers import RotatingFileHandler
from src.config import check_config
from src.fetch import fetch_prices
from src.validate import validate_prices, PayloadValidationError
from src.transform import transform_prices
from src.load import get_engine, save_raw, load_clean

Path("logs").mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    handlers=[
        RotatingFileHandler("logs/pipeline.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
log = logging.getLogger("pipeline")


def run():
    """One full pass through the pipeline. Returns the number of new rows loaded."""
    check_config()                               # stop early if .env is missing anything
    engine = get_engine()

    data, fetched_at = fetch_prices()
    save_raw(data, fetched_at, engine)          # raw copy first, before any checks
    validated = validate_prices(data)
    clean_df = transform_prices(validated, fetched_at)
    inserted = load_clean(clean_df, engine)

    log.info("Run finished: %d new rows loaded", inserted)
    return inserted


def main():
    """Run the pipeline and return an exit code: 0 = success, 1 = failure."""
    try:
        run()
        return 0
    except PayloadValidationError as error:
        log.error("Payload rejected by validation: %s", error.problems)
        return 1
    except Exception:
        log.exception("Pipeline crashed")
        return 1


if __name__ == "__main__":
    sys.exit(main())


"""
Path("logs").mkdir(exist_ok=True):	Create the logs folder if it doesn’t exist
logging.basicConfig(...):	Send every log message to the screen and to logs/pipeline.log. This also catches the messages from fetch.py, validate.py, and load.py.
run():	The chain itself, one stage per line
save_raw before validate_prices:	If validation rejects the data, the original is still saved for investigation
except PayloadValidationError:	A bad payload: log the exact list of problems
except Exception:	Anything unexpected (network, database): log the full error trace
return 0 or return 1:	The exit code. 0 means success, and anything else means failure.
sys.exit(main()):	Hands that code to whoever launched the script
if __name__ == "__main__":	Run main() only when the file is started directly, not when imported (same as Lagos)
"""
