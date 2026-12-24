# CoinGecko Crypto Price Pipeline

An automated, containerised data pipeline that fetches cryptocurrency prices from the [CoinGecko API](https://www.coingecko.com/en/api) every hour, validates and cleans them, stores them in PostgreSQL, and shows them on a Grafana dashboard. It is orchestrated with Apache Airflow and sends email alerts when a run fails or the data goes stale.

**Stack:** Python · Pydantic · SQLAlchemy · PostgreSQL · Docker Compose · Apache Airflow 3 · Grafana · pytest

![Grafana dashboard showing bitcoin price and latest prices](docs/images/grafana-dashboard.png)


---

## What it does

- Calls CoinGecko once an hour for five coins (bitcoin, ethereum, tether, binancecoin, solana): price, market cap, 24-hour change and CoinGecko's own "last updated" time.
- Saves the **untouched JSON response** first, so the original data is never lost.
- **Validates** the payload with Pydantic: no empty responses, no missing coins, positive prices, no future timestamps.
- **Transforms** the nested JSON into flat, typed rows with UTC timestamps.
- **Loads** the rows into PostgreSQL in a way that is safe to repeat: re-running or retrying never creates duplicates.
- Shows the results in **Grafana**, with a coin selector, a latest-prices table and auto-refresh.
- Sends an **email when an Airflow task fails**, and a second email through **Grafana when no fresh data has arrived for 2 hours**.

---

## Architecture

```mermaid
flowchart LR
    API["CoinGecko API"] --> F

    subgraph AF["Airflow DAG: crypto_prices_hourly"]
        F["fetch"] --> V["validate"] --> L["load (transform + insert)"]
    end

    F -->|raw JSON| RAW[("staging.raw_prices")]
    L --> CP[("analytics.crypto_prices")]
    CP --> G["Grafana dashboard and freshness alert"]
    AF -. run history .-> META[("Airflow metadata DB")]
    AF -. failure email .-> MAIL["Email"]
    G -. stale-data email .-> MAIL
```

![Airflow Grid view with hourly runs](docs/images/airflow-grid.png)

### Pipeline stages

| Stage | Airflow task | Code | What it does |
|---|---|---|---|
| Extract | `fetch` | [`src/fetch.py`](src/fetch.py) | Calls the API (with retries on temporary errors), records `fetched_at` in UTC, saves the raw JSON |
| Validate | `validate` | [`src/validate.py`](src/validate.py) | Pydantic checks on every coin. Fails the run if anything is wrong, listing every problem |
| Transform | `load` | [`src/transform.py`](src/transform.py) | Flattens the JSON into rows, renames columns, converts Unix timestamps to UTC |
| Load | `load` | [`src/load.py`](src/load.py) | Inserts into PostgreSQL with `ON CONFLICT DO NOTHING` |

The transform and load steps share one Airflow task because tasks pass data to each other through XCom, which stores small JSON values. A plain dictionary fits, but a pandas table or Pydantic objects do not.

### Tech stack

| Component | Choice |
|---|---|
| Language | Python 3.13 (Airflow image), 3.10+ for local use |
| HTTP | `requests` with a retry adapter |
| Validation | Pydantic v2 |
| Database | PostgreSQL 16 in Docker |
| Database access | SQLAlchemy + psycopg2 |
| Orchestration | Apache Airflow 3.4.1, LocalExecutor |
| Dashboard and alerting | Grafana |
| Tests | pytest |
| Packaging | Docker Compose |

---

## Data model

**`staging.raw_prices`** is the untouched record of every response received.

| Column | Type | Meaning |
|---|---|---|
| `id` | `BIGSERIAL` | Primary key |
| `fetched_at` | `TIMESTAMPTZ` | When the pipeline asked CoinGecko (UTC) |
| `payload` | `JSONB` | The full API response, exactly as received |

**`analytics.crypto_prices`** holds the clean, validated rows.

| Column | Type | Meaning |
|---|---|---|
| `coin_id` | `TEXT` | CoinGecko's coin ID, such as `bitcoin` |
| `price_usd` | `NUMERIC` | Price in US dollars. `CHECK (price_usd > 0)` |
| `market_cap_usd` | `NUMERIC` | Market capitalisation, may be missing |
| `change_24h_pct` | `NUMERIC` | Price change over the previous 24 hours, in percent, may be missing |
| `last_updated_at` | `TIMESTAMPTZ` | When **CoinGecko** last updated the price |
| `fetched_at` | `TIMESTAMPTZ` | When **this pipeline** asked for it |

**Primary key: `(coin_id, last_updated_at)`.** If a run is retried, or CoinGecko has not updated a price since the previous run, the same key comes back and the row is skipped. `fetched_at` is deliberately not part of the key, because it changes on every retry.

More detail on the field choices is in [`docs/field_decisions.md`](docs/field_decisions.md).

---

## Project structure

```
.
├── dags/
│   └── crypto_pipeline_dag.py      # Airflow DAG: fetch → validate → load, hourly
├── docs/
│   ├── field_decisions.md          # which fields are stored, and why
│   └── images/                     # README screenshots
├── grafana/
│   └── crypto_prices_dashboard.json
├── sql/
│   └── create_tables.sql           # schemas and tables, run on first start
├── src/
│   ├── config.py                   # settings from .env, fail-fast checks
│   ├── fetch.py
│   ├── validate.py
│   ├── transform.py
│   └── load.py
├── tests/                          # 29 unit tests
├── explore_api.ipynb               # exploring the API response
├── dev_pipeline.ipynb              # testbench used while building the scripts
├── main.py                         # runs the pipeline once, outside Airflow
├── docker-compose.yml              # Postgres, Airflow, Grafana
├── pytest.ini
├── requirements.txt
└── .env.example                    # template for your own .env
```

---

## Getting started

### Prerequisites

- [Docker Desktop](https://www.docker.com/products/docker-desktop/), with at least **4 GB of memory** available to Docker
- [Git](https://git-scm.com/)
- A free CoinGecko **Demo** API key (create an account, then use the **Developer Dashboard** to generate a key)
- Python 3.10+ only if you want to run the tests or `main.py` outside Docker

### 1. Clone the repository

```bash
git clone https://github.com/franklyndappah-alt/coingecko-crypto-pipeline.git
cd coingecko-crypto-pipeline
```

### 2. Create your `.env`

```bash
cp .env.example .env
```

Edit `.env` and fill in every value. **Never commit `.env`**: it is listed in `.gitignore`.

| Variable | Used by | Notes |
|---|---|---|
| `COINGECKO_API_KEY` | fetch | Your Demo API key |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | Postgres and the pipeline | Choose your own. Avoid `$` in passwords. |
| `POSTGRES_HOST`, `POSTGRES_PORT` | Scripts on your computer | `localhost` and `5433`. Inside Docker these are overridden to `postgres` and `5432`. |
| `FERNET_KEY` | Airflow | Encrypts saved connections. See below. |
| `AIRFLOW_UID` | Airflow | `50000` |
| `_AIRFLOW_WWW_USER_USERNAME`, `_AIRFLOW_WWW_USER_PASSWORD` | Airflow | The login for the Airflow web UI, created on first start |
| `GRAFANA_ADMIN_PASSWORD` | Grafana | Login for the Grafana web UI (user `admin`) |
| `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM_ADDRESS` | Grafana email alerts | For Gmail, use a Google **app password** |
| `ALERT_EMAIL_TO` | Airflow failure emails | Where failure emails are sent |

Generate a Fernet key (this needs `pip install cryptography`):

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

### 3. Start everything

```bash
mkdir plugins
docker compose up airflow-init
docker compose up -d
docker compose ps
```

- `mkdir plugins` creates a folder Airflow mounts. If it already exists, ignore the message.
- `airflow-init` runs once. It creates Airflow's tables and your login, then exits with code `0`.
- The first start downloads several images, so it can take a few minutes.
- `sql/create_tables.sql` runs automatically the first time Postgres starts with an empty volume.

| Service | Address | Login |
|---|---|---|
| Airflow | http://localhost:8080 | your `_AIRFLOW_WWW_USER_*` values |
| Grafana | http://localhost:3000 | `admin` and your `GRAFANA_ADMIN_PASSWORD` |
| Postgres | `localhost:5433` | your `POSTGRES_*` values |

If a port is busy on your machine, change the **left-hand** number of the matching `ports:` line in `docker-compose.yml`.

### 4. Run the pipeline

In the Airflow UI, find `crypto_prices_hourly`, switch it **on**, and click **Trigger**. All three tasks should turn green. After that it runs at the start of every hour (UTC).

### 5. Set up Grafana

**a) Create a read-only database user.** Grafana only needs to read prices, so give it a user that cannot change anything. Run this on `crypto_db` as your Postgres user, with your own password:

```sql
CREATE USER grafana_reader WITH PASSWORD 'choose_a_different_password';
GRANT CONNECT ON DATABASE crypto_db TO grafana_reader;
GRANT USAGE ON SCHEMA analytics TO grafana_reader;
GRANT SELECT ON analytics.crypto_prices TO grafana_reader;
```

**b) Add the data source.** In Grafana: **Connections → Data sources → Add → PostgreSQL**.

| Field | Value |
|---|---|
| Host URL | `postgres:5432` (the service name and internal port, not `localhost:5433`) |
| Database name | `crypto_db` |
| Username / Password | `grafana_reader` and the password you chose |
| TLS/SSL Mode | `disable` (the connection never leaves Docker's internal network) |

**c) Import the dashboard.** **Dashboards → New → Import**, upload [`grafana/crypto_prices_dashboard.json`](grafana/crypto_prices_dashboard.json), and choose the PostgreSQL data source if asked. The dashboard has a **coin** drop-down, a price chart and a latest-prices table, and refreshes every 5 minutes.

### 6. Set up email alerts (optional)

**Airflow failure email.** In the Airflow UI go to **Admin → Connections → Add** and create a connection:

| Field | Value |
|---|---|
| Connection ID | `smtp_default` |
| Connection type | Email (SMTP) |
| Host / Port | `smtp.gmail.com` / `587` |
| Login / Password | your address and a Google app password |
| Extra | `{"from_email": "your_address", "disable_ssl": true}` |

**Grafana freshness alert.** Create an email contact point (**Alerting → Contact points**) and an alert rule with this query:

```sql
SELECT EXTRACT(EPOCH FROM (now() - MAX(fetched_at))) / 60 AS minutes_since_last_load
FROM analytics.crypto_prices
```

Set the condition to "last value is above `120`", evaluate every 5 minutes with a 5-minute pending period, and choose your contact point.

---

## Monitoring and failure behaviour

| Situation | What happens |
|---|---|
| Temporary API or network error | `fetch.py` retries with backoff, then Airflow retries the task up to 3 times, 5 minutes apart |
| The API keeps failing | The task fails for good, the run is marked failed, and a failure email is sent. The clean table is untouched. |
| CoinGecko returns an empty or incomplete payload | `validate` fails immediately (no retries), and an email names the problem. The raw copy is still saved. |
| A retry or repeat run returns data already stored | Rows with the same `(coin_id, last_updated_at)` are skipped, with no duplicates |
| A required setting is missing from `.env` | The run stops at once with a clear message naming the setting, never its value |
| No fresh data for more than 2 hours | The Grafana freshness alert fires |
| The computer was off for some hours | Those hours are not recovered (see the limitations below) |


![Failure email from Airflow](docs/images/failure-email.png)
![Grafana alert rule](docs/images/grafana-alert-rule.png)


---

## Testing

```bash
pip install -r requirements.txt
python -m pytest -q
```

There are **29 unit tests** covering validation, transformation, the database-loading helpers and the configuration checks. They use made-up data only, so they need no network, no database and no API key.

I also checked the failure paths on purpose:

- an unknown coin ID makes `validate` fail and sends the failure email
- a missing `.env` setting stops the run with exit code `1`
- a duplicate insert is rejected by the primary key, and `ON CONFLICT DO NOTHING` skips it cleanly
- a negative price and a `NULL` price are rejected by the table's constraints
- the freshness alert was fired by temporarily lowering its threshold

`python main.py` runs the whole chain once outside Airflow. It needs the Postgres container running and `.env` filled in.

---

## Design decisions

| Decision | Why |
|---|---|
| Save the raw JSON **before** validating | If validation or transform code has a bug, the original data is still there |
| Validate the whole payload and reject it if anything fails | Bad data never reaches the clean table, and the error lists every problem at once |
| Primary key `(coin_id, last_updated_at)` with `ON CONFLICT DO NOTHING` | Retries and repeat runs are harmless. A price stamped with a given time never changes, so there is nothing to update. |
| Two timestamps, both `TIMESTAMPTZ` in UTC | `last_updated_at` is CoinGecko's clock and `fetched_at` is mine. The gap shows how fresh a price was. |
| `fetched_at` is captured right before the API call and passed along | Nothing invents its own time later in the chain |
| Database constraints as a second line of defence (`CHECK`, `NOT NULL`, primary key) | Even a bug in the Python checks cannot put a bad price in the table |
| Transform runs inside the `load` task | XCom carries JSON values, not DataFrames or Pydantic objects |
| `validate` has no retries, the other tasks retry 3 times | Validating the same payload again gives the same answer. A network error often fixes itself. |
| `catchup=False` and `max_active_runs=1` | No flood of backfill runs after downtime, and no overlapping runs |
| LocalExecutor instead of Celery | One machine and small tasks, so Redis, workers and Flower would add cost and no benefit |
| Airflow's metadata lives in a separate Postgres | A reset or upgrade of Airflow cannot touch the price data, and Grafana never sees Airflow's tables |
| Grafana connects as a read-only user | A dashboard mistake cannot change or delete data |
| Settings and secrets only in `.env`, with a checked-in `.env.example` | Nothing sensitive in code or in Git |
| All published ports bound to `127.0.0.1` | The databases and web UIs are reachable only from the local computer |

---

## Known limitations

- **It runs only while the host is on.** If the laptop sleeps or Docker is closed, no runs happen and no alerts are checked. Airflow does not replay missed hours (`catchup=False`).
- **Missed hours cannot be backfilled by this endpoint.** `/simple/price` returns the current price only, so the data has gaps wherever the machine was off. Historical endpoints exist but depend on the API plan.
- **Alerts have the same limit.** Both the Airflow email and the Grafana alert can only report problems that happen while those services are running.
- **A price only appears when CoinGecko updates it.** A run can legitimately add zero new rows.
- **Local-use defaults.** The Airflow metadata database uses a default login that is reachable only inside Docker's network, and the Grafana image tag is not pinned. Harden both before exposing anything to a network.
- **Never run `docker compose down -v`.** The `-v` flag deletes the volumes, including all stored prices.

## Ideas for next steps

- Run it on an always-on machine, such as a small cloud server, to close the gaps
- Pin image versions, and provision the Grafana data source and dashboard from files
- Run `pytest` in GitHub Actions on every push
- Make the coin list configurable, and add more currencies
- Add integration tests against a temporary Postgres container
- Add Slack alerts alongside email

---

## Data source and credits

Price data comes from the [CoinGecko API](https://www.coingecko.com/en/api). Check CoinGecko's terms for the attribution they require when you publish data or charts built on it.

Related project: [Lagos weather ETL pipeline](https://github.com/franklyndappah-alt/lagos-weather-etl-pipeline), an earlier file-based batch ETL built with SQLite and Windows Task Scheduler.

## Author

**Franklyn Dappah** · [GitHub](https://github.com/franklyndappah-alt) · [LinkedIn](https://www.linkedin.com/in/your-profile)

<!-- Add a LICENSE file (for example MIT) and mention it here if you want others to reuse the code. -->
