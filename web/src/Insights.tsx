import React, { useState } from "react";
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
};
const labels: Record<string, string> = {
  CUSTOMER_NOT_REACHABLE: "Unreachable",
  ADDRESS_ISSUE: "Address issue",
  CUSTOMER_REFUSED: "Refused",
  COD_NOT_READY: "Cash unavailable",
  FUTURE_DELIVERY_REQUESTED: "Future delivery",
  CUSTOMER_NOT_ORDERED: "Disputed order",
  reattempt: "Re-attempt",
  address: "Address change",
  "payment-mode": "Prepaid request",
  rto: "Return to origin",
};
export const label = (s: string) =>
  labels[s] || s.toLowerCase().replaceAll("_", " ");
const money = (v: number) =>
  v.toLocaleString("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  });
export function summary(items: Item[]) {
  const resolved = items.filter((x) => x.resolution_seconds != null);
  const recovered = resolved.filter((x) =>
    ["reattempt", "address", "payment-mode"].includes(x.outcome || ""),
  ).length;
  const avg =
    resolved.reduce((n, x) => n + (x.resolution_seconds || 0), 0) /
    resolved.length;
  return {
    resolved,
    recovered,
    metrics: {
      contacted: items.length,
      resolved: resolved.length,
      rescued_pct: items.length
        ? ((100 * recovered) / items.length).toFixed(1) + "%"
        : "—",
      avg_time_to_resolve: resolved.length
        ? avg < 60
          ? Math.round(avg) + " sec"
          : Math.round(avg / 60) + " min"
        : "—",
    },
  };
}
export function Insights({
  items,
  select,
}: {
  items: Item[];
  select: (key: string, value: string) => void;
}) {
  const [spend, cost] = useState("");
  const { resolved, recovered } = summary(items);
  const replied = items.filter((x) => x.replied).length;
  const totals = new Map<string, number>();
  for (const x of items) totals.set(x.reason, (totals.get(x.reason) || 0) + 1);
  const ranking = [...totals].sort((a, b) => b[1] - a[1]);
  const stages: [string, number][] = [
    ["Contacted", items.length],
    ["Replied", replied],
    ["Resolved", resolved.length],
    ["Recovery action", recovered],
  ];
  return (
    <div className="insights">
      <section>
        <h2>Recovery funnel</h2>
        <small>Share of filtered shipments</small>
        {stages.map(([name, n]) => (
          <div className="bar" key={name}>
            <div>
              {name}
              <b>
                {n.toLocaleString()} ·{" "}
                {items.length
                  ? Math.round((n * 100) / items.length) + "%"
                  : "—"}
              </b>
            </div>
            <progress max={items.length || 1} value={n} aria-label={name} />
          </div>
        ))}
        <p>
          Resolved includes returns. Recovery actions include a confirmed
          re-attempt, address change or prepaid request.
        </p>
      </section>
      <section>
        <h2>Why deliveries failed</h2>
        <small>Select a reason to open its queue</small>
        {ranking.map(([reason, n]) => (
          <button
            className="bar"
            key={reason}
            onClick={() => select("reason", reason)}
          >
            <div>
              {label(reason)}
              <b>{n.toLocaleString()} ↗</b>
            </div>
            <progress value={n} max={items.length} />
          </button>
        ))}
        {!items.length && <p>No shipments match these filters.</p>}
      </section>
      <section>
        <h2>Recorded outcomes</h2>
        <small>Confirmed by the transport system</small>
        {["reattempt", "address", "payment-mode", "rto"].map((action) => (
          <div className="outcome" key={action}>
            {label(action)}
            <b>{resolved.filter((x) => x.outcome === action).length}</b>
          </div>
        ))}
        <button
          className="review"
          onClick={() => select("review", "uncertain")}
        >
          Review uncertain writes · {items.filter((x) => x.uncertain).length} ↗
        </button>
      </section>
      <section className="economics">
        <h2>Potential freight savings</h2>
        <b>
          {money(150 * recovered)} – {money(200 * recovered)}
        </b>
        <p>
          Assumes all {recovered} recovery actions prevent a return at ₹150–₹200
          each. Actual savings require delivery scans and a control group.
        </p>
        <label>
          Total spend for these shipments (₹)
          <input
            type="number"
            min="0"
            step="0.01"
            value={spend}
            placeholder="Enter pilot spend"
            onChange={(e) => cost(e.target.value)}
          />
        </label>
        <div className="outcome">
          Cost per recovery action
          <b>
            {spend !== "" && Number(spend) >= 0 && recovered
              ? money(Number(spend) / recovered)
              : "—"}
          </b>
        </div>
      </section>
    </div>
  );
}
