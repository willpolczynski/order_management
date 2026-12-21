# Trade model and settlement lifecycle

## Entity relationships

```mermaid
erDiagram
  TRADE ||--|{ RECEIPT : identifies
  TRADE ||--o| INSTRUCTION : generates
  TRADE ||--|{ AUDIT_EVENT : records
  INSTRUMENT o|--o{ TRADE : resolves
  ROUTE o|--o{ TRADE : enriches
  INSTRUCTION ||..o| SIM_JOB : correlates
  TRADE {
    uuid id PK
    string source
    string execution_id
    string symbol
    string account
    string counterparty
    string side
    bigint quantity
    numeric price
    string currency
    timestamptz executed_at
    uuid instrument_id FK
    uuid route_id FK
    string status
    int version
  }
  RECEIPT {
    string key PK
    uuid trade_id FK
    jsonb canonical_request
  }
  INSTRUMENT {
    uuid id PK
    string symbol UK
    string market
    string asset_class
  }
  ROUTE {
    uuid id PK
    string account
    string counterparty
    string custodian
    string scenario
  }
  INSTRUCTION {
    uuid id PK
    uuid trade_id FK, UK
    date trade_date
    date due_date
    string calendar_version
    numeric cash_usd
    string direction
    jsonb routing_snapshot
  }
  AUDIT_EVENT {
    uuid trade_id PK, FK
    int version PK
    string previous
    string status
    string actor
    string reason
    uuid correlation_id
    timestamptz recorded_at
  }
  SIM_JOB {
    uuid instruction_id PK
    date due_date
    string outcome
    jsonb command
  }
```

UUIDs identify internal records. The dashed simulator relationship is logical only. Reference IDs may be null before resolution or on rejection. Keep submitted identifiers for diagnosis. Enforce unique (source, execution_id) and unique (account, counterparty) routes. Freeze seeds per run and retain instruction snapshots. Use the trade status as the single lifecycle authority. Version starts at 1 and increases once per transition. Audit order follows version, even when timestamps tie.

Each publishing schema also owns OUTBOX(message_id UUID PK, type, correlation_id, payload JSONB, created_at, lease_until, published_at, attempts). Each consumer schema owns INBOX(consumer, message_id, processed_at) with a composite primary key on the first two columns. Retain receipts, messages and audit history for the entire sandbox run.

## Economic rules

- Validate the closed HTTP schema first. Resolve synthetic symbol to a US equity and account plus counterparty to one simulated custodian. Reject unknown or ineligible references. Never infer a route.
- Normalize execution instants to UTC. Derive trade date in America/New_York. Reject future executions relative to the simulation clock, closed trade dates and dates outside calendar coverage. Due date is the next open day after trade date. Skip weekends and fixture closures. An already due instruction is eligible immediately after acceptance.
- Quantity is 1–999,999,999 whole shares. USD price is positive NUMERIC(12,4). Parse from string using Python Decimal, precision 28. Multiply exactly, then quantize once to USD 0.01 with ROUND_HALF_UP. Store NUMERIC(19,2). Reject a rounded zero obligation. Example: 3 × 0.3350 gives 1.0050 and settles for 1.01. Never calculate money in JavaScript.
- From the submitting account's perspective BUY receives shares and pays USD. SELL delivers shares and receives USD. Both magnitudes are positive. A single simulator outcome represents both legs. No independent leg updates.

## Allowed transitions

| From | To | Trigger and invariant |
|---|---|---|
| New | RECEIVED | Intake transaction commits with receipt |
| RECEIVED | REJECTED | Business rule fails. Record reason, create no instruction |
| RECEIVED | VALIDATED | Eligible execution and references |
| VALIDATED | ENRICHED | Resolve dates, cash and route |
| ENRICHED | INSTRUCTED | Commit unique instruction and outbound command |
| INSTRUCTED | ACKNOWLEDGED | Simulator confirms receipt of the instruction |
| INSTRUCTED | FAILED | Simulator declines the instruction with a reason |
| ACKNOWLEDGED | SETTLED | On or after due date, simulator confirms both legs |
| ACKNOWLEDGED | FAILED | Simulator reports failure of exchange. Neither leg completes |

REJECTED, FAILED and SETTLED are terminal. VALIDATED and ENRICHED are visible in history even when committed with INSTRUCTED. INSTRUCTED means queued for dispatch. Broker confirmation alone cannot advance it.

Match replies to trade and instruction. Defer a result arriving before its acknowledgement using the retry policy. Quarantine mismatches, contradictory outcomes and early settlement. Ignore identical repeated outcomes. Record anomalies in operational logs without changing trade history. A missing response leaves the last confirmed state visible and becomes overdue after the due date.
