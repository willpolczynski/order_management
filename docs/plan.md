# MVP delivery and decision register

## Incremental plan

Each increment depends on the preceding exit demonstration. Product approval of the README decisions and contracts is the entry gate for M1. Estimates follow team capacity and fixture review.

| Increment | Stories | Exit demonstration |
|---|---|---|
| M1 · Reproducible intake | F1, I1, I2 | Start a clean sandbox, submit via Swagger and recover the same trade after restart |
| M2 · Instruction generation | D1, D2, M1a | Trace a valid buy and sell through the queue to instructions and an invalid trade to rejection |
| M3 · Simulated settlement | S1, S2, M2a | Advance a fixed clock through success, decline and settlement failure. Interrupt and restore delivery |
| M4 · Operator review | O1, O2, Q1 | Run the README demonstration from a fresh checkout and reconcile the UI against audit history |

## Prioritized backlog

P0 is required for financial correctness and reliable processing. P1 completes the operator MVP. P2 is deferred pending review. Within a priority, follow milestone order.

| ID · priority | Epic | User story | Acceptance criteria |
|---|---|---|---|
| F1 · P0 | Foundation | As an engineer I can recreate an isolated environment | Compose starts healthy services with seeded data. GitHub Actions runs migrations and Pytest on clean services. Runtime cannot reach external destinations |
| I1 · P0 | Intake | As a feed I can submit one execution and query its receipt | Valid POST returns 202 and a retrievable ID. Numeric JSON price, zero quantity and extra fields return 422 with no writes. Unknown ID returns 404 |
| I2 · P0 | Intake | As a feed I can retry safely | 20 simultaneous identical submissions produce one trade and one initial event. A second key returns 200. Changed economics under either identity return 409 |
| D1 · P0 | Economics | As an operator I can explain each cash amount and due date | Test half-cent rounding, maximum inputs, rounded zero, UTC day boundary, Friday plus Monday closure and missing calendar coverage |
| D2 · P0 | Economics | As an operator I can identify the obligations | BUY receives and SELL delivers. Each valid execution has one immutable instruction. Unknown route is REJECTED with reason and zero instructions |
| M1a · P0 | Messaging | As a support engineer I can recover queued work | Stop RabbitMQ during intake. Restore it and crash the relay after publish. Redelivery produces one instruction and contiguous audit versions |
| S1 · P0 | Simulation | As an operator I can observe successful DvP | Before due date only acknowledgement is visible after dispatch. On due date both legs complete once. Duplicate commands create one job |
| S2 · P0 | Simulation | As an operator I can distinguish failed settlement from delay | Decline and due-date failure record distinct reasons and no exchange. Missing reply leaves the last state unchanged. Terminal states resist conflicting replies |
| M2a · P0 | Messaging | As support I can diagnose and replay exceptions | Deliver sequence 2 first, then sequence 1. Retry completes once. Poison events are parked. Replay preserves IDs and logs show correlation without payloads |
| O1 · P1 | Operations | As an analyst I can locate unsettled trades | React lists trades with status filter and cursor navigation. Fixed dataset pages have no gaps or repeats. Detail shows exact cash, direction, dates and custodian |
| O2 · P1 | Operations | As an analyst I can investigate an exception | Detail shows ordered transitions, times, actors and reasons. Overdue open trades are flagged. Database application role cannot edit audit rows |
| Q1 · P1 | Release | As product owner I can verify the agreed behavior | CI checks schema compatibility, TypeScript build, unit, integration and end-to-end scenarios. Clean demo passes with documented recovery steps |
| O3 · P2 | Operations | As an analyst I can export a filtered history | Export matches selected sandbox trade IDs and ordering and preserves decimal strings |

## Risks, assumptions and dependencies

| Risk or dependency | Impact | Mitigation and owner |
|---|---|---|
| Synthetic calendar differs from market practice | Wrong due date if interpreted as production data | Product owner approves calendar coverage, closure examples and clock policy before M2. Label all views as simulation |
| Upstream reuses execution IDs | Conflicting economics or accidental duplication | Feed contract requires stable source and execution IDs. Engineering enforces both unique constraints and reports conflicts |
| Broker redelivery or process crash | Duplicate obligations or lost results | Engineering tests crash boundaries with real disposable broker and database. Support monitors parked messages and pending age |
| Precision drift across stack | Cash mismatch | Engineering owns decimal boundary fixtures and API string checks through the UI |
| Single database outage or disk exhaustion | Intake unavailable or backlog growth | Operations monitors storage, exercises restart and restore, and reconciles outstanding jobs before replay |
| Simulator mistaken for real settlement | False assurance of liquidity, delivery or compliance | Product owner reviews prominent simulation labels. No funds checks, holdings, regulatory reporting or institutional connectivity |
| Local-only access model | Exposure if shared beyond workstation | Engineering verifies loopback bindings, synthetic allowlists and isolated networks before demo. Reassess before shared hosting |
| Toolchain availability | CI or local demo blocked | Engineering verifies Docker Compose, GitHub Actions service containers, Python and Node versions, PostgreSQL migrations, RabbitMQ permissions and timezone data in M1 |

No throughput target, availability commitment or retention period beyond a sandbox run is assumed. Collect workload and recovery requirements before sizing a persistent environment.
