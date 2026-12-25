export type Entry = {
  event: string;
  at: string;
  body?: string;
  desk?: boolean;
};
export type Thread = { events: Entry[]; status: string };
export type Item = {
  id: string;
  awb: string;
  brand: string;
  reason: string;
  status: string;
  language: string;
  outcome: string | null;
  resolution_seconds: number | null;
  replied: boolean;
  uncertain: boolean;
  stale_write?: boolean;
  updated: string;
  created: string;
  reminder_sent: boolean;
  last_direction: string;
};
export type Queue = {
  items: Item[];
  traffic?: { requests: number; limited: number; failures: number };
};
export const languages: Record<string, string> = {
  en: "English",
  hi: "Hindi",
  hinglish: "Hinglish",
  ta: "Tamil",
};
export const reasons: Record<string, string> = {
  CUSTOMER_NOT_REACHABLE: "Unreachable",
  ADDRESS_ISSUE: "Address issue",
  COD_NOT_READY: "Cash unavailable",
  CUSTOMER_REFUSED: "Refused",
  CUSTOMER_NOT_ORDERED: "Disputed order",
};
const labels: Record<string, string> = {
  ...languages,
  ...reasons,
  FUTURE_DELIVERY_REQUESTED: "Future delivery",
  reattempt: "Re-attempt",
  address: "Address updated",
  "payment-mode": "Prepaid request",
  rto: "Return to origin",
  human: "Desk",
  waiting: "Waiting",
  active: "In progress",
  writing: "Updating",
  confirming: "Confirming",
  closed: "Closed",
  resolved: "Resolved",
  opted_out: "Opted out",
  uncertain: "Verify write",
  ndr_ingested: "NDR received",
  outbound_sent: "Message sent",
  inbound_received: "Customer replied",
  pii_masked: "Personal data masked",
  tms_pending: "Write queued",
  tms_write_attempt: "TMS update requested",
  tms_committed: "TMS confirmed",
  tms_reconciled: "Update verified",
  human_takeover: "Desk took over",
  desk_reply: "Operator replied",
  simulation_confirmed: "Simulation complete",
  simulated_pin_check: "Sample PIN checked",
  opt_out: "Contact stopped",
};
export const label = (s: string) =>
  labels[s] || s.replace("minilm_", "MiniLM · ").replaceAll("_", " ");
export const isOpen = (s: string) =>
  ["waiting", "active", "confirming"].includes(s);
export const needsReview = (x: Item) =>
  x.uncertain || !!x.stale_write || x.status === "human";
export const overdue = (x: Item) =>
  (isOpen(x.status) || x.status === "human") &&
  Date.now() - Date.parse(x.created) >= 7200000;
const stamp = new Intl.DateTimeFormat("en-IN", {
  timeZone: "Asia/Kolkata",
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
});
const date = new Intl.DateTimeFormat("en-IN", {
  timeZone: "Asia/Kolkata",
  day: "numeric",
  month: "short",
});
export const time = (s: string) => stamp.format(new Date(s));
export const day = (s: string) => date.format(new Date(s));
export function duration(sec: number) {
  if (sec < 60) return Math.floor(sec) + "s";
  if (sec < 3600) return Math.floor(sec / 60) + "m";
  if (sec < 86400)
    return Math.floor(sec / 3600) + "h " + Math.floor((sec % 3600) / 60) + "m";
  return (
    Math.floor(sec / 86400) + "d " + Math.floor((sec % 86400) / 3600) + "h"
  );
}
export const age = (s: string) =>
  duration(Math.max(0, (Date.now() - Date.parse(s)) / 1000));
export async function api<T>(
  path: string,
  token = "",
  body?: object,
  signal?: AbortSignal,
): Promise<T> {
  const timeout = AbortSignal.timeout(body ? 180000 : 95000);
  const r = await fetch("/api/" + path, {
    headers: {
      ...(body ? { "Content-Type": "application/json" } : {}),
      ...(token ? { Authorization: "Bearer " + token } : {}),
    },
    method: body ? "POST" : "GET",
    body: JSON.stringify(body),
    signal: signal ? AbortSignal.any([timeout, signal]) : timeout,
  });
  if (!r.ok)
    throw Error(
      (
        {
          401: "Check your access token.",
          404: "Shipment or conversation unavailable.",
          409: "Case state changed. Refresh and check its timeline.",
          422: "Please check your entry and try again.",
          429: "Request limit reached. Try again shortly.",
        } as Record<number, string>
      )[r.status] || "Service unavailable. Check the timeline before retrying.",
    );
  return r.json();
}
export const issue = (e: unknown) =>
  e instanceof Error ? e.message : "Unable to complete the request.";
