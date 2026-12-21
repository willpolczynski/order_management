# Integration contract notes

The [OpenAPI specification](openapi.yaml) defines JSON over HTTP. Proposed local Swagger UI path is /docs. The simulator has no HTTP callback or public control endpoint.

## Example submission

POST /v1/trades with Idempotency-Key `demo-order-001` and Content-Type `application/json`

```json
{
  "source":"SIM-FEED", "execution_id":"SIM-001",
  "symbol":"SIM-ALFA", "account":"SIM-A1", "counterparty":"SIM-P1",
  "side":"BUY", "quantity":100, "price":"12.3456", "currency":"USD",
  "executed_at":"2026-06-05T14:30:00Z"
}
```

With the fixture clock at noon New York time that Friday and Monday open, the initial 202 body is

```json
{"id":"00000000-0000-4000-8000-000000000001","status":"RECEIVED","version":1}
```

Poll GET /v1/trades/{id} and GET /v1/trades/{id}/events. A 202 confirms durable receipt only. Before instruction creation the instruction field is null. History includes rejection or failure reasons.

## Retry rules

The key is sandbox-wide. Compare validated fields after normalizing price to four decimals and execution time to UTC, ignoring JSON field order. Same key and same content returns 200 with the current identity, status and version. A new key with the same execution and economics binds another receipt to that trade and returns 200. Reuse of either identity with changed content returns 409. Check key conflicts first. Resolve uniqueness races by rolling back and rereading both identities. Schema errors return 422 without reserving a key. On uncertain delivery reuse the original key.

## Private RabbitMQ contract v1

Each JSON envelope carries message_id (UUID stable on retry), correlation_id (trade UUID), type (routing key below), occurred_at (UTC RFC 3339) and payload. Use one durable queue per logical consumer. All identifiers are synthetic.

| Routing key | Producer → consumer | Required payload |
|---|---|---|
| trade.received.v1 | Intake → worker | trade_id |
| dvp.submit.v1 | Worker → simulator | trade_id, instruction_id, custodian, account, counterparty, symbol, direction, quantity, cash_usd, due_date |
| dvp.reply.v1 | Simulator → worker | trade_id, instruction_id, sequence, outcome, reason, effective_date |

The example command pays "1234.56" for 100 SIM-ALFA shares with direction RECEIVE and custodian SIM-C1 on 2026-06-08. SELL uses DELIVER. Amounts are fixed two-place strings and dates use YYYY-MM-DD. Sequence 1 is ACKNOWLEDGED or DECLINED. Only an acknowledgement permits sequence 2, SETTLED or FAILED. DECLINED maps to FAILED. Negative outcomes require a reason code. Otherwise reason is null. Use effective_date from the simulation clock for the due-date guard.

Fixture routes map SIM-P1 to success, SIM-P2 to decline and SIM-P3 to failure at maturity for SIM-A1. Reject conflicting command bodies for the same instruction. Repeat deliveries reuse the stored job and original reply IDs. Unknown contract versions go to quarantine.
