import os
from datetime import timedelta

import pendulum
from airflow.providers.smtp.notifications.smtp import SmtpNotifier
from airflow.sdk import dag, task

ALERT_TO = os.environ.get("ALERT_EMAIL_TO")

# Email sent when a task fails for good (after its retries are used up).
# If ALERT_EMAIL_TO isn't set, no callback is attached and the DAG still works.
failure_email = (
    SmtpNotifier(
        to=ALERT_TO,
        subject="[crypto-pipeline] Task {{ ti.task_id }} failed",
    )
    if ALERT_TO
    else None
)


@dag(
    dag_id="crypto_prices_hourly",
    schedule="@hourly",
    start_date=pendulum.datetime(2026, 12, 1, tz="UTC"),
    catchup=False,
    max_active_runs=1,
    default_args={
        "retries": 3,
        "retry_delay": timedelta(minutes=5),
        "on_failure_callback": failure_email,
    },
    tags=["crypto", "coingecko"],
)
def crypto_prices_hourly():

    @task
    def fetch():
        from src.config import check_config
        from src.fetch import fetch_prices
        from src.load import get_engine, save_raw

        check_config()
        data, fetched_at = fetch_prices()
        save_raw(data, fetched_at, get_engine())      # raw copy first, before any checks
        return {"data": data, "fetched_at": fetched_at.isoformat()}

    @task(retries=0)
    def validate(payload):
        from src.validate import validate_prices

        validate_prices(payload["data"])               # raises if anything is wrong
        return payload

    @task
    def load(payload):
        from datetime import datetime

        from src.load import get_engine, load_clean
        from src.transform import transform_prices
        from src.validate import validate_prices

        validated = validate_prices(payload["data"])
        fetched_at = datetime.fromisoformat(payload["fetched_at"])
        clean_df = transform_prices(validated, fetched_at)
        return load_clean(clean_df, get_engine())

    load(validate(fetch()))


crypto_prices_hourly()


"""
Piece	In plain words
from airflow.sdk import dag, task;	In Airflow 3, the dag decorator turns a function into a DAG, and task calls inside it become tasks.
schedule="@hourly";	Run at the start of every hour (UTC). This replaces Windows Task Scheduler from Lagos.
start_date;	The earliest date the schedule counts from. A fixed past date is the normal pattern.
catchup=False;	Don’t run every hour missed since start_date. Without it, Airflow would try to backfill.
max_active_runs=1;	Never let two runs overlap
default_args;	Every task retries up to 3 times, waiting 5 minutes between tries
@task(retries=0);	This task overrides the default, so no retries
load(validate(fetch()));	Chains the tasks. Each result flows into the next, and that’s also what sets the order.
crypto_prices_hourly():	Calling the decorated function at the bottom makes the DAG discoverable. Without it, Airflow sees nothing.
"""