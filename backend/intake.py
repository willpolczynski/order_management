from datetime import UTC
from decimal import Decimal
from typing import Annotated, Literal
from uuid import uuid4

from psycopg.types.json import Jsonb
from pydantic import AwareDatetime, BaseModel, Field, field_validator

Synthetic = Annotated[str, Field(pattern=r"^SIM-[A-Z0-9-]{1,32}$")]


class Execution(BaseModel, extra="forbid"):
    source: Synthetic
    execution_id: Synthetic
    symbol: Synthetic
    account: Synthetic
    counterparty: Synthetic
    side: Literal["BUY", "SELL"]
    quantity: int = Field(strict=True, ge=1, le=999999999)
    price: str = Field(pattern=r"^(0|[1-9][0-9]{0,7})(\.[0-9]{1,4})?$")
    currency: Literal["USD"]
    executed_at: AwareDatetime

    @field_validator("executed_at", mode="before")
    @classmethod
    def timestamp(cls, value):
        if not isinstance(value, str) or "T" not in value.upper():
            raise ValueError("Expected RFC3339 timestamp")
        return value

    @field_validator("price")
    @classmethod
    def normalize(cls, value):
        if Decimal(value) <= 0:
            raise ValueError("Expected positive price")
        return format(Decimal(value), ".4f")


class Conflict(Exception):
    pass


def receive(db, key, trade):
    body = trade.model_dump(mode="json")
    body["executed_at"] = trade.executed_at.astimezone(UTC).isoformat()
    # Always acquire locks in the same namespace order. At READ COMMITTED
    # the next statement sees the winning transaction after a concurrent retry.
    for identity in ("key:" + key, f"trade:{trade.source}:{trade.execution_id}"):
        db.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))", (identity,))
    existing = db.execute(
        "SELECT t.* FROM trades t JOIN receipts r ON t.id=r.trade_id WHERE r.key=%s",
        (key,),
    ).fetchone()
    if not existing:
        existing = db.execute(
            "SELECT * FROM trades WHERE source=%s AND execution_id=%s",
            (trade.source, trade.execution_id),
        ).fetchone()
    if existing:
        if body != existing["execution"]:
            raise Conflict()
        row = existing
    else:
        uid = uuid4()
        row = db.execute(
            """INSERT INTO trades(id,source,execution_id,execution,price)
            VALUES (%s,%s,%s,%s,%s) RETURNING *""",
            (uid, trade.source, trade.execution_id, Jsonb(body), Decimal(trade.price)),
        ).fetchone()
        db.execute(
            "INSERT INTO audit(trade_id,version,status,actor) VALUES (%s,1,'RECEIVED','intake')",
            (uid,),
        )
        db.execute(
            """INSERT INTO outbox(message_id,correlation_id,type,payload)
            VALUES (%s,%s,'trade.received.v1',%s)""",
            (uuid4(), uid, Jsonb({"trade_id": str(uid)})),
        )
    db.execute(
        "INSERT INTO receipts VALUES (%s,%s) ON CONFLICT DO NOTHING", (key, row["id"])
    )
    return {k: row[k] for k in ("id", "status", "version")}, not existing
