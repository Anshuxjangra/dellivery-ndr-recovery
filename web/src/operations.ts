import { label, needsReview, overdue, type Item } from "./data.ts";

export function priority(x: Item) {
  if (x.uncertain)
    return {
      rank: 1,
      tag: "Verify first",
      action:
        "Check the courier record before another booking. Escalate any mismatch to dispatch.",
    };
  if (x.stale_write)
    return {
      rank: 2,
      tag: "Pending >2m",
      action:
        "Check recovery on the next worker sweep. Do not submit another booking.",
    };
  if (x.status === "human" && x.last_direction === "inbound_received")
    return {
      rank: 3,
      tag: "Reply due",
      action:
        "Read the latest customer message and reply from the desk. Automation is paused.",
    };
  if (x.status === "human")
    return {
      rank: 4,
      tag: "Desk review",
      action:
        "Check the cause of the handoff and agree on the next step with dispatch.",
    };
  if (overdue(x))
    return {
      rank: 5,
      tag: "Open >2h",
      action:
        "Review the last exchange before takeover. Avoid sending a second reminder.",
    };
  return null;
}

export function prioritized(items: Item[]) {
  return items
    .flatMap((item) => {
      const task = priority(item);
      return task ? [{ item, task }] : [];
    })
    .sort(
      (a, b) =>
        a.task.rank - b.task.rank ||
        Date.parse(a.item.updated) - Date.parse(b.item.updated) ||
        a.item.id.localeCompare(b.item.id),
    )
    .map((x) => x.item);
}
export type Dimension = "brand" | "language" | "reason";
export const recovered = (x: Item) =>
  x.resolution_seconds != null &&
  ["reattempt", "address", "payment-mode"].includes(x.outcome || "");
export function groupBy(items: Item[], key: Dimension) {
  const groups = new Map<string, Item[]>();
  for (const item of items) {
    const group = groups.get(item[key]) ?? [];
    group.push(item);
    groups.set(item[key], group);
  }
  return Array.from(groups, ([name, list]) => {
    const count = list.filter(recovered).length;
    return {
      name,
      title: key === "brand" ? name : label(name),
      total: list.length,
      replied: list.filter((x) => x.replied).length,
      recovered: count,
      rate: Math.round((count * 1000) / list.length) / 10,
      review: list.filter(needsReview).length,
    };
  }).sort(
    (a, b) =>
      b.review - a.review ||
      b.total - a.total ||
      a.title.localeCompare(b.title),
  );
}

// CSV contains grouped counts only. Keep spreadsheet interpreters from evaluating labels.
function safeCell(value: string | number) {
  const raw = String(value)
    .replace(/[\u0000-\u001f\u007f]/g, " ")
    .trim();
  const safe = /^[=+@\-＝＋＠－]/u.test(raw) ? "'" + raw : raw;
  return '"' + safe.replaceAll('"', '""') + '"';
}
export function reportCSV(
  groups: ReturnType<typeof groupBy>,
  key: Dimension,
  sample: boolean,
) {
  return (
    "\uFEFF" +
    [
      [
        "Workspace",
        key,
        "Contacted",
        "Replied",
        "Recovery actions",
        "Recovery %",
        "Needs review",
      ],
      ...groups.map((g) => [
        sample ? "Sample" : "Live",
        g.title,
        g.total,
        g.replied,
        g.recovered,
        g.rate,
        g.review,
      ]),
    ]
      .map((row) => row.map(safeCell).join(","))
      .join("\r\n") +
    "\r\n"
  );
}
