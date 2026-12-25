# Dellivery recovery architecture

The pilot turns a failed delivery report into one confirmed courier instruction or a human review. The shipment number (AWB) identifies a parcel within a sandbox tenant. The transport management system (TMS) owns dispatch and payment status. PostgreSQL records what the customer approved and what the agent could verify.

## Request and data flow

```mermaid
flowchart TD
    Customer["Customer web chat"] --> API["FastAPI routes"]
    Judge["Evaluation client"] --> API
    Desk["React Ops desk"] --> API
    API --> Orchestrator["Conversation service"]
    API --> Ops["Desk queries and manual actions"]
    Worker["Poll, remind and recover"] --> Orchestrator
    Worker --> Adapter
    Orchestrator --> Rules["Rules, language and brand policy"]
    Rules --> Model["Optional local MiniLM intent hint"]
    Orchestrator --> Adapter["TMS adapter"]
    Adapter --> TMS["Sandbox NDR feed and shipment API"]
    Adapter --> DB[("Neon PostgreSQL")]
    Orchestrator --> DB
    Ops --> DB
    Ops --> Adapter
    API --> Preview["Practice chat and guided examples"]
    Preview --> Rules
```

[FastAPI](app/main.py) serves the Vite build and API on Render. The [routers](app/api/routes.py) validate requests and guard operator endpoints. Evaluation requests supply their own sandbox key. Background polling uses the optional deployment key. A unique tenant and AWB pair lets polling and evaluation converge on one thread. Practice chat uses an encrypted cursor and simulated results. Guided examples use fixtures. Neither writes to the shipment queue.

## How a customer turn becomes a booking

1. The [orchestrator](app/services/orchestrator.py) takes a PostgreSQL advisory lock for the conversation. A second confirmation waits, then reads the latest state. Desk takeover and reminder decisions use the same lock.
2. The [state machine](app/domain/state_machine.py) interprets the message in context. Rules handle safety, fields and confirmation. A local encoder can suggest an intent on eligible unresolved turns. It has no TMS credentials or permission to execute actions.
3. An incomplete request stays active. A corrected address needs a landmark and serviceable PIN. A proposed slot uses India time. A proposal moves to confirming. A correction changes what needs approval. STOP suppresses further contact immediately, even if its remote write later fails.
4. For an approved action, a short transaction stores the encrypted payload, a PENDING ledger entry and a timeline event before the HTTP write. The lock uses a separate connection so the process can commit that transaction and still serialize turns.
5. The [adapter](app/integrations/tms/client.py) sends the same [key](app/domain/identity.py) on every attempt. It hashes the AWB, action and sorted JSON payload after Unicode NFC and whitespace normalization. A verified result commits the ledger and resolves the case. A prepaid request records a link request only.

```mermaid
sequenceDiagram
    participant A as Agent
    participant D as PostgreSQL
    participant T as TMS
    A->>D: Commit PENDING and approved payload
    A->>T: POST action with stable key
    T--xA: Response lost after booking
    A->>T: GET shipment
    alt Approved fields match
        A->>D: Record reconciliation and COMMITTED
    else Verification unavailable or conflicting booking
        A->>D: Mark uncertain and route to desk
    else Safe to retry
        A->>T: Retry same action and key within budget
    end
```

A timeout cannot establish failure. Verification compares action-specific fields. The client backs off on 429 and server errors and permits at most three write attempts. A crash may leave PENDING after an external success. The [worker](app/services/worker.py) checks stale entries after two minutes and starts recovery with a read. [Manual verification](app/services/review.py) reads the TMS without replaying the mutation. Exactly-once external effects depend on TMS idempotency and observable shipment state.

## Data model

The [Alembic schema](app/db/migrations/versions/001.py) defines four application tables.

| Table | Key and relationship | Purpose |
|---|---|---|
| threads | id, unique (tenant, awb) | Current status, language, brand, reason, encrypted tenant key and city, encrypted draft or proposal, reminder flag, outcome and timestamps |
| timeline_events | increasing id, conversation_id references threads.id | Ordered event name, encrypted body and timestamp. A trigger rejects updates, deletes and truncation |
| tms_write_ledger | (tenant, idempotency_key), conversation_id references threads.id | Action, encrypted payload, state, attempt count and last change |
| quotas | tenant | Request timestamps for a sliding window shared across processes |

A thread has many events and can have several distinct writes, for example a booking followed by an opt-out. The ledger prevents replay of the same approved action within a tenant. It does not deduplicate arbitrary inbound chat messages.

## Decisions and operating limits

| Decision | Benefit | Cost or failure mode |
|---|---|---|
| Synchronous evaluation turns | The judge sees replies after the write decision | Backoff and the 24 requests per minute per tenant budget add latency. Reads and retries also consume capacity |
| In-process worker and PostgreSQL locks | No extra queue service, shared coordination across workers | An idle host can sleep. The 30-minute reminder and subsequent handoff run on the next eligible sweep. A slow write occupies a lock connection |
| Local [intent classifier](app/services/understanding.py) and templates | Predictable wording and no external prompt containing a transcript | Restricted vocabulary misses some paraphrases. Ask for clarification or transfer to an operator |
| Reversible masking and encrypted storage | Authorized operators can inspect the original exchange | Trusted local parsing sees restored text. Metadata including AWB is readable. Protect the vault seed and customer chat links |
| One thread per tenant and AWB | Simple duplicate ingestion handling | A later independent failure on the same parcel would need an episode identifier |

The desk counts acknowledged recovery actions as provisional rescues. Final delivery scans and a comparison cohort are required to measure avoided returns. See [discovery](docs/discovery.md), [pilot limits](README.md#pilot-limits) and the [database cutover procedure](docs/database-cutover.md).
