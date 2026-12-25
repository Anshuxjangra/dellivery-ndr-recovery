# Five-day pilot decision

Ritu (last-mile operations) owns RTO economics. Fatima’s 40-person Gurugram desk needs an exception queue and immediate control. Customers need a short exchange in their language. Couriers rely on one accurate instruction before dispatch. Brands pay ₹150–200 per return.

Today 18% of COD orders fail at first attempt. Agents call from spreadsheets, reach about 35%, and often miss the return cutoff. A missed call and a refusal need different questions. A disputed order may belong to another household member. Ask once, never pressure, and require explicit approval before returning it. Treat STOP as immediate withdrawal.

## Four-week decision

Compare randomized AWBs within brand, reason and region against the current desk. Keep assignment through retries. Report counts, confidence intervals and missing terminal scans after the same follow-up window. Confirm with Ritu that the 31% baseline uses first-failure COD shipments as denominator.

|Measure|Definition and decision|
|---|---|
|Coverage|Share of eligible NDRs with first chat available within 30 minutes of attempt. Target 100%. Track customer replies separately against 35% phone reach.|
|RTO|Distinct returned AWBs / eligible NDR AWBs. Move from 31% to below 24%.|
|Re-attempt success|Delivered on next attempt / completed re-attempts. Above 70%. Report pending attempts separately.|
|Rescue|Delivered after intervention / eligible NDRs. Console shows an early proxy using acknowledged recovery actions.|
|Resolution|Median failure-to-confirmed-outcome below two hours. Also inspect p95 and unresolved age. Console times start at ingestion.|
|Cost|Channel, compute and desk minutes in INR / verified rescues. Review above ₹10. Estimate incremental savings against control, never count every booking as freight saved.|

## Boundaries and rollout

Poll because webhooks can drop. Limit traffic per tenant, persist intent before sending, verify ambiguous writes and hand off unresolved cases. One reminder after 30 minutes of silence, then desk after another 30. Customers can correct a proposal before approval. TMS handles payment. No collecting money, refunds, discounts, free delivery, voice campaign or courier routing. Web chat proves the interaction. Production reach requires an authenticated channel and receipts.

Start with shadow review and a small brand cohort. Week one, sample confirmations by language, compare exact payloads with courier scans, watch duplicate bookings, queue age, 429s, stale writes, unserved PINs, opt-outs and complaints daily. Pause on duplicate mutation, privacy leakage or post-STOP contact. A local multilingual encoder helps with unfamiliar phrasing. It can miss context or confuse intents, especially after filtering private words. Require replay and redaction tests for changes. Confirmation, safety and write permissions remain deterministic.

If a wrong slot is reported, tell the desk “We recorded a time the customer didn’t intend. I’ll ask dispatch to hold that attempt, confirm what reached the courier and have a person agree the correction with the customer. I’ll report the affected count and next update time.” Preserve the confirmation, compare ledger and shipment, suspend affected automation, coordinate one correction, add a regression case and reconcile before restarting.
