import json
from typing import Literal
from uuid import UUID, uuid4
import psycopg
from psycopg.rows import dict_row
from fastapi import FastAPI, Header, Response, Query
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.openapi.docs import get_swagger_ui_html
from swagger_ui_bundle import swagger_ui_path
from intake import Conflict, Execution, receive

app = FastAPI(title="SettlementHub · Synthetic intake", docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=swagger_ui_path))


@app.get("/docs", include_in_schema=False)
def docs():
    return get_swagger_ui_html(
        openapi_url="/openapi.json",
        title="SettlementHub",
        swagger_js_url="/static/swagger-ui-bundle.js",
        swagger_css_url="/static/swagger-ui.css",
        swagger_favicon_url="/static/favicon-32x32.png",
        swagger_ui_parameters={"validatorUrl": None},
    )


def connect():
    return psycopg.connect(row_factory=dict_row, connect_timeout=4)


def error(status, code, detail):
    data = dict(code=code, detail=detail, request_id=str(uuid4()))
    print(json.dumps(data), flush=True)
    return JSONResponse(data, status_code=status)


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return error(
        422, "INVALID_INPUT", "Check " + ".".join(map(str, exc.errors()[0]["loc"]))
    )


@app.exception_handler(Conflict)
async def conflict(request, exc):
    return error(409, "CONFLICT", "Key or execution already used with different data")


@app.exception_handler(psycopg.OperationalError)
async def unavailable(request, exc):
    return error(503, "UNAVAILABLE", "Retry with the same key")


@app.exception_handler(Exception)
async def unexpected(request, exc):
    return error(500, "INTERNAL", "Unexpected error")


@app.post(
    "/v1/trades",
    status_code=202,
    responses={
        200: {"description": "Existing receipt"},
        409: {"description": "Identity conflict"},
    },
)
def submit(
    trade: Execution,
    response: Response,
    idempotency_key: str = Header(pattern=r"^[A-Za-z0-9_-]{1,80}$"),
):
    with connect() as db:
        receipt, created = receive(db, idempotency_key, trade)
    response.status_code = 202 if created else 200
    print(
        json.dumps(dict(event="intake", trade_id=str(receipt["id"]), created=created)),
        flush=True,
    )
    return receipt


fields = "id,execution,status,version,NULL AS instruction,false AS overdue"


@app.get("/v1/trades")
def trades(
    status: Literal[
        "RECEIVED",
        "VALIDATED",
        "ENRICHED",
        "INSTRUCTED",
        "ACKNOWLEDGED",
        "SETTLED",
        "FAILED",
        "REJECTED",
    ]
    | None = None,
    limit: int = Query(25, ge=1, le=100),
    cursor: UUID | None = None,
):
    with connect() as db:
        filters = []
        args = []
        if cursor:
            anchor = db.execute(
                "SELECT received_at FROM trades WHERE id=%s", (cursor,)
            ).fetchone()
            if not anchor:
                return error(422, "INVALID_CURSOR", "Unknown cursor")
            filters.append("(received_at,id)<(%s,%s)")
            args.extend([anchor["received_at"], cursor])
        if status:
            filters.append("status=%s")
            args.append(status)
        where = " WHERE " + " AND ".join(filters) if filters else ""
        rows = db.execute(
            f"SELECT {fields} FROM trades"
            + where
            + " ORDER BY received_at DESC,id DESC LIMIT %s",
            [*args, limit + 1],
        ).fetchall()
        return dict(
            items=rows[:limit],
            next_cursor=rows[limit - 1]["id"] if len(rows) > limit else None,
        )


@app.get("/v1/trades/{id}")
def detail(id: UUID):
    with connect() as db:
        return db.execute(
            f"SELECT {fields} FROM trades WHERE id=%s", (id,)
        ).fetchone() or error(404, "NOT_FOUND", "Unknown trade")


@app.get("/v1/trades/{id}/events")
def history(id: UUID):
    with connect() as db:
        rows = db.execute(
            """SELECT version,status,reason,actor,recorded_at,trade_id AS correlation_id
        FROM audit WHERE trade_id=%s ORDER BY version""",
            (id,),
        ).fetchall()
        return {"items": rows} if rows else error(404, "NOT_FOUND", "Unknown trade")
