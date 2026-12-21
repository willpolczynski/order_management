# Architecture decision · Modular monolith with asynchronous workers

Use one Python codebase and one PostgreSQL instance. A shared transaction can enforce the trade, instruction and audit invariants. Separate processes let HTTP traffic continue during a broker outage. The trade-off is coordinated schema releases and a shared database failure domain. Revisit service separation if independent scaling or ownership becomes necessary.

```mermaid
flowchart LR
  F[Synthetic feed] --> A[FastAPI]
  U[React / TypeScript] -->|queries| A
  A --> D[(PostgreSQL)]
  D -->|committed outbox| P[Relay]
  P --> Q[RabbitMQ]
  Q -->|trade and status events| W[Domain worker]
  W --> D
  Q -->|DvP commands| S[Custodian simulator]
  S -->|own schema and outbox| D
```

## Ownership and delivery

1. Intake validates the HTTP shape and resolves duplicate keys. Commit receipt, trade, initial audit event and outbox row together before returning 202. Queries read committed PostgreSQL data. A broker outage delays processing. A database outage yields 503 and clients retry with the same key.
2. The relay leases pending rows with row locks and SKIP LOCKED, publishes persistent messages to durable queues using mandatory routing, then records delivery after publisher confirmation and no return. Expired leases are reclaimable. A crash after publish can cause redelivery.
3. Consumers insert a unique inbox record and lock the trade before checking state and version. Commit updates, audit and any next outbox rows together, then acknowledge. Duplicate deliveries are acknowledged without effects. Validation, enrichment and instruction creation share one worker transaction with separate audit entries.
4. The simulator only reads its own schema and command queue. Persist one job per instruction and enqueue acknowledgement atomically. A scheduler locks due jobs and commits a single outcome with its result event. The domain worker consumes replies. Only this worker changes lifecycle status after intake.
5. Retry transient consumer failures after 5 s, 30 s and 120 s using durable retry queues and confirmed handoff before acknowledgement. Park exhausted deliveries and malformed events in a dead-letter queue. Retry unpublished outbox rows with capped backoff and alert on age. Preserve identifiers during controlled replay. Investigate missing replies against simulator job history before replay. Never manufacture a financial failure from a timeout.

## Operations and trust

Bind UI and API to loopback. Keep RabbitMQ, PostgreSQL and the simulator on private Compose networks. Deny runtime outbound connections, bundle Swagger UI assets locally and allow no configurable payment destinations. Use distinct least-privilege database roles, queue permissions and uncommitted local secrets. Shared access requires a separate authentication, authorization and data review.

Emit JSON logs with UTC time, level, component, correlation ID, trade/instruction/message IDs when available, attempt, duration and stable error code. Exclude payloads and secrets. Audit entries are append-only for application roles. Monitor queue depth, oldest pending outbox age, overdue instructions, duplicate counts and dead letters. Flag any dead letter and outbox delays over 60 seconds. Readiness checks database access for HTTP and broker connectivity for consumers. Liveness checks process health.

## Proposed repository after approval

```text
README.md
docs/                         design, contracts, decisions and runbooks
backend/
  settlementhub/
    api/                      FastAPI routes, schemas, errors and Swagger
    intake/                   receipts and execution identity
    reference/                instruments, routes, calendar and clock
    settlement/               financial rules, transitions and instructions
    audit/                    history and query projections
    infrastructure/           PostgreSQL, RabbitMQ, inbox and outbox
    workers/                  consumer and relay entry points
  simulator/                  isolated custodian process and scheduler
  migrations/                 versioned database migrations
  tests/{unit,contract,integration,e2e}/
frontend/src/{api,trades,history}/   typed client and operator views
fixtures/                     synthetic seeds and scenario clock
compose.yaml                  local topology
.github/workflows/ci.yml      contract, Pytest and frontend checks
```

Domain rules depend on interfaces for repositories, calendar and clock. Infrastructure implements them. Routes and consumers invoke the same application services. The simulator shares only versioned message contracts. CI should compare FastAPI's generated OpenAPI with the approved contract and exercise real disposable PostgreSQL and RabbitMQ instances.
