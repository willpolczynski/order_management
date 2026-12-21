"""Read-only data sources for a single synthetic account."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from uuid import UUID
import requests

API = "http://127.0.0.1:8000/v1/trades"


def gross(row):
    e = row["execution"]
    return (Decimal(e["price"]) * e["quantity"]).quantize(
        Decimal(".01"), rounding=ROUND_HALF_UP
    )


def samples():
    result = []
    for i, (symbol, side, qty, price, status) in enumerate(
        [
            ("ALFA", "BUY", 350, "128.4500", "RECEIVED"),
            ("NOVA", "SELL", 120, "214.8500", "ACKNOWLEDGED"),
            ("ORBI", "BUY", 800, "52.1025", "INSTRUCTED"),
            ("LUMA", "BUY", 240, "93.2800", "SETTLED"),
            ("VERA", "SELL", 500, "42.3500", "FAILED"),
            ("NOVA", "BUY", 75, "211.7000", "SETTLED"),
            ("ORBI", "SELL", 420, "51.9500", "SETTLED"),
            ("ALFA", "BUY", 125, "125.4600", "SETTLED"),
            ("LUMA", "SELL", 600, "91.3300", "SETTLED"),
            ("VERA", "BUY", 100, "41.1200", "SETTLED"),
        ]
    ):
        instant = datetime(2026, 6, 12, 18, 36, tzinfo=timezone.utc) - timedelta(
            minutes=i * 47, days=i // 3
        )
        execution = dict(
            account="SIM-A1",
            source="SIM-FEED",
            counterparty="SIM-P3" if status == "FAILED" else "SIM-P1",
            symbol="SIM-" + symbol,
            side=side,
            quantity=qty,
            price=price,
            execution_id=f"SIM-{8432 - i}",
            executed_at=instant.isoformat(),
        )
        stages = ["RECEIVED", "VALIDATED", "ENRICHED", "INSTRUCTED", "ACKNOWLEDGED"]
        stages = (
            stages[: stages.index(status) + 1]
            if status in stages
            else stages + [status]
        )
        events = [
            dict(
                status=s,
                recorded_at=(
                    instant + timedelta(minutes=j, days=int(j == 5))
                ).isoformat(),
                reason="Simulated delivery failed" if s == "FAILED" else None,
            )
            for j, s in enumerate(stages)
        ]
        result.append(
            dict(id=str(i), execution=execution, status=status, events=events)
        )
    return result


def fetch(path="", params=None):
    response = requests.get(API + path, params=params, timeout=5, allow_redirects=False)
    response.raise_for_status()
    return response.json()


def load(account):
    if account is None:
        return samples()
    result = []
    cursor = None
    while True:
        page = fetch(params={"limit": 100, "cursor": cursor})
        result.extend(r for r in page["items"] if r["execution"]["account"] == account)
        cursor = page["next_cursor"]
        if not cursor:
            return result


def history(row, account):
    if account is None:
        return row["events"]
    if row["execution"]["account"] != account:
        raise ValueError("Account mismatch")
    return fetch(f"/{UUID(row['id'])}/events")["items"]


def matches(row, query, side, status):
    e = row["execution"]
    return (
        (side == "All sides" or e["side"] == side.upper())
        and (status == "All statuses" or status.upper() == row["status"])
        and any(
            query.strip().upper() in e[k] for k in ("execution_id", "symbol", "source")
        )
    )
