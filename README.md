# SettlementHub

**Milestone 1 · Synthetic trade intake**

SettlementHub will accept synthetic US equity executions, derive settlement obligations and track simulated delivery versus payment (DvP). An operator should be able to answer three questions for each execution. What is due? Did both legs settle? What evidence supports that status?

## Client order dashboard

Start a local, read-only demo with Python 3.12. No Docker or database is needed for the sample portfolio.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run streamlit_app.py
```

On Windows PowerShell, activate with `.venv\Scripts\Activate.ps1`. Open [Orders](http://127.0.0.1:8501). Choose Failed in the status filter to see the simulated failure reason under Order details. Reset the filters to restore the ten sample executions. Totals cover all matching pages.

### View stored executions

Start intake below first. Stop the demo with Ctrl+C and run the following in the activated environment.

```sh
SETTLEMENT_ACCOUNT=SIM-A1 python -m streamlit run streamlit_app.py
```

In PowerShell set `$env:SETTLEMENT_ACCOUNT="SIM-A1"` before starting Streamlit. The server loads all pages from the local intake API, filters to the configured account before rendering and fetches history only for the selected execution. Use Refresh after submitting a trade. An empty account or service outage never falls back to samples.

This is a single-account sandbox. Account selection is server configuration, not authentication. Keep both services local and synthetic. Shared client access requires authenticated users and API-level account authorization. Each order shown represents one executed trade. The sample portfolio illustrates later lifecycle states, while stored executions currently remain RECEIVED.

## Review guide

1. [Architecture and proposed repository](docs/architecture.md) covers process boundaries, message delivery and recovery.
2. [Trade model, ER diagram and lifecycle](docs/domain.md) defines financial rules and allowed transitions.
3. [OpenAPI contract](docs/openapi.yaml) specifies intake and operator queries. [Worked examples](docs/contracts.md) follow one trade across HTTP and RabbitMQ.
4. [Delivery plan](docs/plan.md) links milestones to prioritized stories, acceptance tests and risks.

## Decisions for approval

| Proposed default | Consequence |
|---|---|
| One execution produces one gross USD instruction | Whole shares only. No allocations, netting, fees, amendments, cancellations or partial fills within an instruction. |
| T+1 using a versioned synthetic calendar | A controllable clock makes weekends, holidays and late submissions reproducible. |
| Simulated atomic exchange | Both obligations complete together or neither completes. No account balances, real assets, clearing or payment rails. |
| Local, single-tenant sandbox | Only seeded fictional parties and instruments. No customer records, external adapters, SWIFT traffic or public deployment. |

## Planned settlement demonstration

Submit a buy for 100 shares at USD 12.3456. Retry the request while RabbitMQ is offline. Restore the broker and advance the simulation to the due date. The operator should see one instruction, USD 1,234.56 due, one settlement and an ordered history. Repeat with a simulated delivery failure and verify neither leg completes.

## Run intake locally

Use Docker Compose v2 and OpenSSL. Generate the local .env once on first setup. Preserve it with the PostgreSQL volume across restarts.

```sh
umask 077
test -e .env || printf 'POSTGRES_PASSWORD=%s\nAPP_PASSWORD=%s\n' "$(openssl rand -hex 24)" "$(openssl rand -hex 24)" > .env
docker compose up -d --build
docker compose run --rm api python -m pytest -q -p no:cacheprovider
```

Open [Swagger UI](http://127.0.0.1:8000/docs) and submit the [example](docs/contracts.md) with its Idempotency-Key. Expect 202, then 200 for a retry. Retrieve the returned ID and its events after running `docker compose restart`. Tests add synthetic records. Stop with `docker compose down` to keep the database volume.

The backend supports intake and read endpoints today. Trades remain RECEIVED with pending outbox rows. The design documents describe subsequent validation, RabbitMQ processing, simulated settlement and the React dashboard. Keep this unauthenticated sandbox on loopback.
