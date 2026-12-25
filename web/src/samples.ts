import { type Entry, type Item, type Thread } from "./data";
type RecordSet = Item & Thread;
const now = Date.now();
const minutes = (n: number) => new Date(now - n * 60000).toISOString();
const samples: RecordSet[] = [];
function example(
  brand: string,
  reason: string,
  language: string,
  status: string,
  ago: number,
  minutesOpen: number,
  turns: string[],
  outcome: string | null = null,
  uncertain = false,
) {
  const index = samples.length;
  const created = minutes(ago + minutesOpen),
    updated = minutes(ago);
  const events: Entry[] = [{ event: "ndr_ingested", at: created }];
  turns.forEach((body, i) => {
    const at = minutes(
      ago + minutesOpen * (1 - i / Math.max(1, turns.length - 1)),
    );
    events.push({
      event: i % 2 ? "inbound_received" : "outbound_sent",
      at,
      body,
    });
    if (i % 2) events.push({ event: "pii_masked", at });
  });
  if (outcome || uncertain)
    events.splice(
      events.length - 1,
      0,
      ...[
        "tms_pending",
        "tms_write_attempt",
        uncertain ? "tms_uncertain_needs_reconcile" : "tms_committed",
      ].map((event) => ({ event, at: updated })),
    );
  if (status === "human") events.push({ event: "human_takeover", at: updated });
  if (status === "opted_out") events.push({ event: "opt_out", at: updated });
  samples.push({
    id: "example-" + index,
    awb: "DLV" + (82741653 + index * 1679),
    brand,
    reason,
    language,
    status,
    updated,
    created,
    events,
    outcome,
    uncertain,
    replied: turns.length > 1,
    resolution_seconds: outcome ? minutesOpen * 60 : null,
    reminder_sent: false,
    last_direction: turns.length % 2 ? "outbound_sent" : "inbound_received",
  });
}
const reach = "CUSTOMER_NOT_REACHABLE",
  address = "ADDRESS_ISSUE",
  cod = "COD_NOT_READY",
  refused = "CUSTOMER_REFUSED";
example("Aster & Co.", reach, "en", "confirming", 2, 9, [
  "We missed you on our delivery run. Which day and time would work for another attempt?",
  "I was at work. Can you come tomorrow?",
  "Would you prefer morning, afternoon or evening?",
  "Evening works best for me.",
  "Try delivery again tomorrow evening? Reply YES to confirm or NO to change.",
]);
example("Studio Clay", address, "hi", "human", 4, 126, [
  "पता नहीं मिला। क्या आप घर का नंबर और पिनकोड भेज सकते हैं?",
  "किसी से बात करवाइए।",
  "हमारी टीम जाँच करेगी।",
]);
example(
  "Northline",
  cod,
  "hinglish",
  "resolved",
  7,
  18,
  [
    "Cash ready nahi tha. Online payment link chahiye?",
    "Haan, link bhejo.",
    "Prepaid payment link mangwayein? Haan ya nahi likhein.",
    "Haan sahi hai",
    "Payment link request ho gaya. Payment abhi confirm nahi hua.",
  ],
  "payment-mode",
);
example("Tamarind", refused, "ta", "waiting", 9, 0, [
  "டெலிவரி மறுக்கப்பட்டது. மீண்டும் அனுப்பவா அல்லது திருப்பி அனுப்பவா?",
]);
example(
  "Forma",
  reach,
  "en",
  "human",
  14,
  44,
  [
    "When can we try again?",
    "Tomorrow morning",
    "Try again tomorrow morning?",
    "Yes",
    "Our team will review the booking.",
  ],
  null,
  true,
);
example(
  "Aster & Co.",
  address,
  "en",
  "resolved",
  19,
  28,
  [
    "Please send your corrected address, landmark and PIN.",
    "Flat 8, Demo Lane, near Park, 110016",
    "Use Flat 8, Demo Lane, near Park, Delhi 110016?",
    "Yes",
    "Your delivery address has been updated.",
  ],
  "address",
);
example("Northline", reach, "hi", "active", 21, 5, [
  "दोबारा डिलीवरी के लिए कौन सा दिन ठीक है?",
  "कल",
  "सुबह, दोपहर या शाम में से कौन सा समय ठीक है?",
]);
example(
  "Studio Clay",
  refused,
  "en",
  "resolved",
  30,
  11,
  [
    "Would you like another attempt or a return?",
    "Please return it.",
    "Send the parcel back?",
    "Yes",
    "Return request recorded.",
  ],
  "rto",
);
example("Tamarind", cod, "en", "opted_out", 45, 3, [
  "Would you like a prepaid link?",
  "STOP",
]);
example(
  "Forma",
  reach,
  "en",
  "resolved",
  58,
  22,
  [
    "When can we try again?",
    "Today afternoon",
    "Try delivery again this afternoon?",
    "Yes",
    "Your next delivery attempt is scheduled.",
  ],
  "reattempt",
);
example(
  "Aster & Co.",
  cod,
  "ta",
  "resolved",
  83,
  31,
  [
    "கட்டண இணைப்பு வேண்டுமா?",
    "ஆம்",
    "ஆன்லைன் கட்டண இணைப்பு கோரவும். சரியா?",
    "சரி",
    "இணைப்பு கோரப்பட்டது.",
  ],
  "payment-mode",
);
example("Northline", address, "hinglish", "waiting", 18, 0, [
  "Address nahi mila. House number, street, landmark aur PIN bhejiye.",
]);
export { samples };
