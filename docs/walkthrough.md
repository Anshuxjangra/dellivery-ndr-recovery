# Twenty-minute recovery walkthrough

Practice explaining the decisions in your own words. Before the interview, open the [dashboard](https://dellivery-ndr-recovery.onrender.com/), [architecture](../ARCHITECTURE.md) and [orchestrator](../app/services/orchestrator.py). Use fictional details. Keep credentials and real conversation URLs off screen.

## Minutes 0–3 · Explain the business problem

A courier misses a COD delivery. The desk has a short window to reach the customer before a return costs the brand ₹150–₹200. Ask what the customer needs in their language, confirm the change and record one verified instruction. A successful booking still needs a delivery scan before it counts as a saved order.

Show **Queue**, **Needs review**, then **Insights**. Explain why a case with a disputed order gets a different opener from a missed call. Point out that the sample workspace is simulated.

## Minutes 3–7 · Trace a correction

Choose **Walkthrough → Lost response**. Pause when the customer changes their mind. Predict the final slot before advancing.

- Follow the two [evaluation routes](../app/api/routes.py) into `start` and `turn`. Where is the tenant key stored? Why can a second tenant use the same AWB?
- Open [state_machine.py](../app/domain/state_machine.py) and [replies.py](../app/domain/replies.py). Identify the difference between a draft, a proposed action and an executable decision. Show why accepting an offer can still require a second confirmation.
- In the address scenario, identify the serviceability read. Explain which details survive an invalid PIN. The existing city is retained, so a move to a new city needs human review.
- Show the [dialogue tests](../tests/test_dialogue.py). Explain how to test a correction followed by an ambiguous “yes”.

## Minutes 7–12 · Defend one correct write

Switch the courier response from a matching read to a conflicting slot and then to a denied read. Use **Show outcome** each time. Explain why all three cases send one write, while only the matching read supports a success message. In **Queue → Priority**, show where a desk agent would investigate an uncertain write.

Draw the two transaction boundaries from memory. First record the approved payload and PENDING state. Then call the TMS. Finally record commitment or uncertainty with the related event. The conversation lock spans these steps on a dedicated connection.

| Interview question | Point to demonstrate |
|---|---|
| Two confirmations arrive together. What prevents duplicate bookings? | The second turn waits on the advisory lock and rereads state. The ledger key is unique per tenant and the same key travels to the TMS. |
| The courier saves a slot and the response disappears. What happens? | Read the shipment, compare approved fields and reconcile an exact match. Inspect [test_verify](../tests/test_tms.py). |
| The read also fails. Do you send again? | Stop automatic retries, mark the case uncertain and let the desk verify without issuing a mutation. |
| The process dies before it records success. Who notices? | The [worker](../app/services/worker.py) checks stale PENDING entries. A cold or sleeping service can delay that check. |
| Why can’t you guarantee a single effect everywhere? | The database and TMS do not share a transaction. Correctness also depends on the remote idempotency contract and the visibility of remote state. |

## Minutes 12–16 · Explain the model and safety

Use **Try a conversation** with “I prefer paying with my debit card”. Inspect the proposal before replying. A payment link request does not prove payment. Start a fresh conversation and try STOP.

Trace [understanding](../app/services/understanding.py) and the [model](../app/integrations/intent/model.py). Describe when rules take priority, which features reach the encoder, and how low confidence leads to clarification. Explain why model similarity cannot authorize a booking. The trusted parser needs the original address. The classifier receives restricted vocabulary IDs. Authorized operators can decrypt message bodies.

Explain the two evaluation denominators. Replay scores full supplied threads on a fixed date. The 50-turn diagnostic tests harder paraphrases. Neither measures delivery success. Pick one missed paraphrase from the diagnostic and propose a new regression test.

## Minutes 16–20 · Handle an incident

**Ops head:** “You sent the driver in the morning. Our customer asked for evening. What are you doing about it?”

**Suggested response:** “I’ll ask dispatch to hold the attempt and put a person on this shipment. We’ll compare the customer’s last approval with our recorded request and the slot the courier received. We’ll confirm the corrected slot with the customer before dispatch changes it. I’ll update you in 30 minutes with the affected shipment count and whether we need to pause this flow.”

Show the timeline, preserve evidence and identify whether the error occurred in extraction, approval or dispatch. Takeover prevents further automated replies after it commits. It cannot recall a request already sent. A correction needs dispatch coordination and an audit trail.

For week one, compare eligible AWBs against a randomized control group within brand, region and reason. Track final RTO, next-attempt success, median and p95 resolution time, duplicate writes, opt-outs and unresolved cases. Report missing scans separately. Pause affected automation on a duplicate booking, privacy incident or contact after STOP. See [rollout targets](discovery.md).

## Three-line submission draft

A multilingual web chat helps customers reschedule missed COD deliveries, correct addresses or request prepaid links, with an Ops desk for exceptions.
FastAPI, React, PostgreSQL and local MiniLM combine explicit approval with a write ledger and shipment checks after lost responses.
Next I would compare final delivery scans against a control group and improve ambiguous requests in each language.
