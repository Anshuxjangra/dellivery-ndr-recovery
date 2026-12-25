# Dellivery NDR recovery

## Before automated evaluation

[Render Free](https://render.com/docs/free) sleeps after 15 minutes without inbound traffic. The first request can time out or return a temporary gateway error while the service starts.

1. Before sending either evaluation POST, call [GET /health](https://dellivery-ndr-recovery.onrender.com/health).
2. If the request times out or returns HTTP 502, 503 or 504, wait 5 seconds and retry **only the health check** for up to 120 seconds total. Proceed when HTTP 200 returns JSON with `"status":"ok"`. If the service stays unavailable, report the failure.
3. Run the [evaluation requests](#evaluation-contract) unchanged. Avoid blindly replaying a timed-out message POST because it may already have advanced the conversation.

[Open guided demo](https://dellivery-ndr-recovery.onrender.com/?demo=1) · [Watch the 75-second walkthrough](https://raw.githubusercontent.com/Anshuxjangra/dellivery-ndr-recovery/main/docs/walkthrough.mp4) · [Ops sign-in](https://dellivery-ndr-recovery.onrender.com/?login=1) · [Release status](https://dellivery-ndr-recovery.onrender.com/health)

[Explore the sample desk](https://dellivery-ndr-recovery.onrender.com/) without credentials. The 12 fictional shipments and their metrics are illustrative. Choose **Try a conversation** and send “Can I pay online?” followed by “yes”. Practice uses the same decision engine with a simulated result. Only PIN 110016 is enabled in practice. Use fictional inputs. Messages go to the server for processing and the browser holds encrypted conversation state in memory. Practice never calls the TMS or populates the live queue.

**Ops sign in** opens the authenticated workspace. Search by AWB or brand with `/`. **Needs review** shows handoffs, uncertain writes and delayed writes. **Open >2h** uses elapsed time since ingestion. **Verify** checks existing TMS records without submitting a new booking. Metrics reflect the selected filters. Rescues count recovery actions pending actual delivery.

[Try the local AI example](https://dellivery-ndr-recovery.onrender.com/?demo=intent) to see a debit-card request become a confirmation question. The video covers the first four cases.

The guided demo needs no credentials. Select **Lost response** and press **Play**. A customer moves a delivery from morning to evening. Watch the write counter when the response disappears. The other examples show Hindi address repair, a Tamil prepaid request and English opt-out. Each uses fixed sample data with an in-memory transport and the application's decision and write logic. The PIN result in the example is simulated. These cases are isolated from the live queue.

A FastAPI and PostgreSQL pilot for failed COD deliveries. The React desk and customer chat are served on the same origin. [Discovery and rollout criteria](docs/discovery.md) cover the desk workflow, economics and incident response.

## Try a lost booking response

Open the [interactive walkthrough](https://dellivery-ndr-recovery.onrender.com/?demo=1). In **Lost response**, select a simulated courier response and choose **Show outcome**. The same conversation runs through the application’s TMS write policy using an in-memory transport. The customer corrects morning to evening before confirming.

| Courier response | Write calls | Verification reads | Result |
|---|---:|---:|---|
| Acknowledged | 1 | 0 | Confirm the evening booking |
| Response lost, slot matches | 1 | 1 | Confirm the saved slot |
| Response lost, morning found | 1 | 1 | Route to dispatch without overwriting the conflicting slot |
| Response lost, read denied | 1 | 1 | Route to the desk without promising success |

The simulated counter measures outbound attempts. Use **Play** to inspect the approval and the verification step. The simulation never calls the sandbox or writes to the live ledger.

## Operations tools

- **Priority** orders uncertain writes, pending writes older than two minutes, outstanding customer replies with the desk, remaining handoffs and open cases older than two hours. Within each group the oldest update goes first. This is a triage rule, not a predicted RTO probability.
- **Insights** groups the current selection by brand, language or failure reason. Open a row to see matching shipments. **Export CSV** includes the group label and aggregate counts and rates. It omits AWBs, conversation IDs, addresses and chat text. Treat small groups and brand names as internal information.
- The authenticated desk shows queue connectivity and observed TMS traffic for the current server process across tenants, even when the queue is filtered. It retains the last 500 requests within 15 minutes and resets on restart. Failures count timeouts, transport errors and HTTP 5xx. Rate limits count HTTP 429. A quiet period gives no evidence of TMS availability. No synthetic probes consume courier quota.

## Reviewer access and test logins

The [sample workspace](https://dellivery-ndr-recovery.onrender.com/) opens in a private browser window without a login. Choose **Walkthrough** → **Lost response** → **Play**. Check that the simulated write counter stays at one after verification. Switch to **Queue** and try **Try a conversation** with fictional details. The public workspace cannot take over live shipments.

- **Evaluation** requires the evaluator’s own sandbox key and AWB. Use the [two API calls](#evaluation-contract). No operator login is required.
- **Customer chat** uses the private conversation link available from **Open chat** in the authenticated desk.
- **Operator access** uses the OPS_TOKEN generated during [local setup](#local-setup). There is no shared public operator password. Locally, create an evaluation thread, sign in with your generated token, choose **Take over**, then send a customer message. It should appear in the thread without an automated response. Use a separate thread to test STOP.

## Feature status

| Area | Implemented | Evidence or limit |
|---|---|---|
| M1 Discovery | Workflow, economics, rollout and KPIs | [Two-page pilot note](docs/discovery.md) |
| M2 Transport | Polling, pagination, shared quota, backoff and reconciliation | [Fault injection tests](tests/test_tms.py) |
| M3 Conversations | Four language variants, confirmed actions, one reminder, escalation and opt-out | [Dialogue tests](tests/test_dialogue.py). Sleeping instances delay background work |
| M4 Write-back | Persistent ledger, append-only events and read-only verification | [Data model and failure sequences](ARCHITECTURE.md) |
| M5 Operations | Filtered queue, thread, timeline, takeover and Insights | Sample cases are illustrative. Live actions require a token |
| M6 Safety | Local input filtering, encrypted message bodies, restricted logs and policy checks | [Safety checks](tests/test_policy.py). Use synthetic shipments only |
| Extras | Brand policies, offline replay, cost calculator, native scripts and sandbox PIN lookup | The pilot has no outbound voice calls |

## AI usage log

| Work | Tool and contribution | Verification and limits |
|---|---|---|
| Design and implementation | OpenAI Codex assisted with architecture, Python and React code, migrations, tests and documentation | Static checks, PostgreSQL integration tests and browser exercises cover the pilot paths |
| Debugging and deployment | Codex ran fault simulations, configured Neon and Render, and assisted with data transfer and verification | Compared source and destination rows, reopened an encrypted conversation and checked a synthetic duplicate confirmation |
| Language experiments | Codex assisted with examples and evaluation code. The running app uses a local MiniLM encoder | Development data influenced the implementation. The [challenge set](tools/challenge.tsv) is a separate diagnostic, not a blind benchmark |

The development assistant has no role in processing deployed chat messages. The local classifier has no tool access. [Walkthrough notes](docs/walkthrough.md) trace the implementation and its failure modes.

## How the language model contributes

The service runs a [multilingual MiniLM transformer](app/integrations/intent/NOTICE.md) on its CPU. It performs semantic intent matching. All customer-facing wording comes from four reviewed sets of templates. No inference API key, model download on startup or per-turn model fee is required.

1. The state machine handles known patterns, explicit approvals, opt-outs, safety checks and data collection. The classifier runs only on unresolved turns with no pending proposal or draft and active automation.
2. The feature filter rejects long messages, digits, email markers and sensitive patterns. Only IDs from a 299-word delivery vocabulary reach the encoder. No identity, instance of a shipment, prior transcript or TMS key is provided. Unknown words are dropped. Insufficient coverage skips inference.
3. Mean-pooled embeddings are matched to 117 synthetic reference phrases by cosine similarity. A prediction must score at least 0.70, lead the next class by 0.09 and have matching subject evidence. Return proposals require 0.82 and 0.15. These scores are not probabilities.
4. The model can suggest a question or route to the desk. It cannot set dates, invent address fields, authorize a write or override STOP. Brand policy still applies. Low confidence, missing files, runtime errors or a 750 ms inference deadline fall back to the rules. Ops can inspect the MiniLM event in the private timeline.

Check `intent_model` on `/health` for `minilm` or `rules`. Set `ENABLE_INTENT_MODEL=false` and restart to disable inference. To compare the exact same turns with and without the encoder, run `.venv/bin/python -m tools.score_intent`.

The [50 hand-written challenge turns](tools/challenge.tsv) emphasize paraphrases missed by rules. Earlier runs matched 19/50 with rules and 42/50 with the hybrid agent. After reviewing misses and revising the rules, local matches reached 29/50 and 50/50 respectively. These examples now serve as regression checks. This small development comparison measures intent selection only. It is separate from the 300 pilot threads and does not predict hidden-test accuracy. The restricted vocabulary can miss slang or discard meaningful context. Monitor abstentions and customer corrections by language.

## Local setup

See [.env.example](.env.example) for variable names and safe placeholders. The script below creates a private file with fresh local secrets. Use Python 3.12+, uv, Node 22.12+ and a dedicated PostgreSQL database. The database role needs schema creation rights for Alembic. Create a sandbox tenant through [the TMS](https://d2fx6o52qv8n2b.cloudfront.net/) using its documented tenant endpoint. Keep the key private.

```sh
uv sync --frozen --python 3.12
(cd web && npm ci && npm run build)
umask 077
# Run once in a new checkout. Keep SECRET stable across restarts.
.venv/bin/python - <<'PY'
from cryptography.fernet import Fernet
import secrets
with open('.env','x') as f:
    print('DATABASE_URL=postgresql+asyncpg://USER:PASSWORD@localhost/ndr',file=f)
    print('SECRET='+Fernet.generate_key().decode(),file=f)
    print('OPS_TOKEN='+secrets.token_urlsafe(32),file=f)
    print('ENABLE_EVAL_HOOKS=true',file=f)
    print('TMS_KEY=',file=f)
PY
```

Edit the database URL and optional polling key in the private shell file. Quote values containing shell metacharacters. Run `./run.sh` to migrate and start on [localhost:8010](http://127.0.0.1:8010). Sign in with OPS_TOKEN. The console keeps the token in memory. Select a shipment and choose **Open chat**. Try “kal shaam ko bhej do” on a day when tomorrow is eligible. Check the proposed date, then reply “haan”. **Take over** pauses automation and unlocks desk replies. STOP permanently suppresses messages on that tenant and AWB.

Polling starts immediately when TMS_KEY is set and repeats five minutes after each pass. Each key has its own sliding window, shared by processes using the same database. Allow several minutes for 2,000 events. Use a separate key for evaluation to avoid competing with the feed. Leaving TMS_KEY empty runs only on-demand ingestion. One waiting reminder is due at 30 minutes and desk handoff at 60 minutes. The worker checks every 30 seconds.

## Evaluation contract

Enable only in the isolated pilot. See [local OpenAPI](http://127.0.0.1:8010/docs). Both endpoints finish their work before responding.

```text
POST /api/eval/conversations
{"awb":"<shipment>","tms_api_key":"<tenant key>"}
→ {"conversation_id":"<opaque id>","messages":[{"text":"..."}]}

POST /api/eval/conversations/{id}/messages
{"text":"Tomorrow morning"}
→ {"messages":[{"text":"..."}]}
```

A repeated start reuses the thread. Suppressed turns return an empty messages array. The evaluation key is encrypted with the thread and never replaces the poller key. The chat link is a bearer capability. Anyone holding it can read and reply to that thread. Keep links private.

## Architecture and failure handling

- `app/api` validates requests and guards operations with a bearer token. `app/domain` parses English, Hindi, Hinglish and Tamil locally. No third-party language model is called. Ambiguous language can require clarification. Existing shipment city is retained for corrections. Dates use IST and exclude Sunday. PINs require a positive serviceability response.
- `app/services` serializes turns, takeovers and reminder decisions with transaction-scoped PostgreSQL advisory locks. Once a takeover commits, automation cannot reply. An already submitted external request cannot be recalled. Each shipment has one thread per tenant for the pilot.
- `app/db` stores encrypted bodies, pending proposals and a write ledger. Before sending, commit PENDING with the hash of AWB, action and canonical payload. `app/integrations/tms` sends that same key on every attempt. After transport ambiguity or a server error, verify the precise shipment fields first. A matching read commits without replay. A failed verification read stops retries. Rate reservations include verification reads and retries.
- A worker rechecks stale PENDING records after two minutes. For UNCERTAIN_NEEDS_RECONCILE, inspect the timeline and compare shipment state with the approved request in the authenticated desk. Escalate mismatches to dispatch before manual correction. Never issue a fresh booking blindly. Local opt-out remains in force on remote failure.
- `app/privacy` tokenizes entire inbound text including residual street details. Structured logs allow only predefined events, time and numeric status. Access logs are disabled. The trusted desk can read original text. Do not enable SQL parameter, request body or capability URL logging upstream.
- Optional shell setting `BRANDS='{"Example":{"greeting":"Namaste","languages":["hi","en"],"actions":["address","reattempt"]}}'` controls opening tone, languages and allowed actions. Use reviewed greetings. Unsupported requests go to the desk. Opt-out always wins.

## Checks

[GitHub Actions](.github/workflows/checks.yml) runs static checks, the backend suite against disposable PostgreSQL, the intent diagnostic, dashboard tests and the Vite build. It uses no production credentials. Run `node --test web/test/*.mjs` with Node 24 for the desktop logic tests. The supplied customer pack stays outside Git and is evaluated locally.

```sh
.venv/bin/mypy app
.venv/bin/python -m pytest -q
# For the database integration test, supply a separate empty PostgreSQL URL
# in TEST_DATABASE_URL. Never run sweeps on the pilot database during tests.
set -a
. ./.env
set +a
: "${TEST_DATABASE_URL:?Set a dedicated local test database first}"
DATABASE_URL="$TEST_DATABASE_URL" .venv/bin/alembic upgrade head
TEST_DATABASE_URL="$TEST_DATABASE_URL" .venv/bin/python -m pytest -q
.venv/bin/python -m app.services.evaluate /path/to/sample_conversations.jsonl 900
```

The 900 is illustrative total INR spend. The JSON report breaks results down by language and expected outcome. Add `--strict` for a nonzero exit on any mismatch. The incorrect execution count flags decisions to act that disagree with the expected outcome or checked fields. Offline replay sends no courier requests. On the supplied v1.1 set, local replay matched 300/300 outcomes with 183 provisional recovery actions. Replay uses a Monday fixture to test relative days without a Sunday collision. It checks extracted address, PIN rejection, date and slot fields. Empty threads score as no reply. Separate tests cover reminders, forbidden dates, authorization, concurrent approvals, crash recovery, 429/500 and lost responses. The pilot set was used during development. This score does not estimate unseen accuracy or confirmed deliveries.

The desk counts opened threads as contacted, acknowledged business actions including RTO as resolved, and acknowledged address, prepaid or re-attempt actions over all threads as provisional rescued percentage. Average resolution time is in seconds in the API. Payment requests can still be pending. Actual cost per rescue and RTO reduction require final delivery scans and observed costs.

## Pilot limits

Use only synthetic sandbox data on the public pilot. Free hosting can sleep, so polling, reminders and recovery can run late. Before exposing real shipments, isolate evaluation from production, add identity-bound customer sessions, operator roles and tenant isolation, external ingress throttling, key rotation, retention controls and monitoring. Replace local chat availability with approved outbound delivery and receipts. Validate new language variants and run load and dispatch reconciliation trials. There is no outbound voice integration.

## Reviewing a release

The free Render Blueprint tracks commits on main when Blueprint Auto Sync is enabled. For an existing standalone service, select On Commit under Auto-Deploy. Keep both resources on the free plan. Compare the first 12 characters from `git rev-parse HEAD` with the revision returned by `GET /health` after a successful deployment. Local runs report `local`. A healthy response alone does not establish which revision is serving traffic.

In the desk, filters apply to the queue and Insights. Choose a failure reason in Insights to inspect matching shipments. For uncertain writes, select **Verify**. The server reads the shipment and compares its fields to the approved payload. A match closes the review without contacting the customer. A mismatch stays open for dispatch. This action never sends another TMS mutation. The spend field applies to the current selection. Update it when changing filters. Freight figures describe the scenario where every qualifying action prevents an RTO. Confirmed returns count toward resolution only. A later opt-out suppresses contact and preserves previously recorded business outcomes.

The Render Blueprint requires a private NEON_DATABASE_URL for a direct Neon endpoint. Keep the same VAULT_SEED when migrating. See the [PostgreSQL cutover procedure](docs/database-cutover.md).
