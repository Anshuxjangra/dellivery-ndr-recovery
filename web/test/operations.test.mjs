import test from "node:test";
import assert from "node:assert/strict";
import { prioritized, groupBy, reportCSV } from "../src/operations.ts";
const item = {
  brand: "Sample",
  language: "en",
  created: "2020-01-01",
  updated: "2020-01-01",
  status: "waiting",
  id: "do-not-export",
  awb: "secret-awb",
};
test("priority respects uncertainty, stalled writes and oldest replies", () => {
  const cases = [
    { ...item, id: "late" },
    { ...item, status: "resolved" },
    { ...item, id: "desk", status: "human" },
    {
      ...item,
      id: "recent",
      status: "human",
      last_direction: "inbound_received",
      updated: "2020-02-01",
    },
    { ...item, id: "old", status: "human", last_direction: "inbound_received" },
    { ...item, id: "stalled", status: "writing", stale_write: true },
    { ...item, id: "verify", status: "opted_out", uncertain: true },
    { ...item, status: "opted_out" },
  ];
  assert.deepEqual(
    prioritized(cases).map((x) => x.id),
    ["verify", "stalled", "old", "recent", "desk", "late"],
  );
});
test("recovery rates exclude returns and unacknowledged actions", () => {
  const groups = groupBy(
    [
      { ...item, resolution_seconds: 0, outcome: "address", replied: true },
      { ...item, outcome: "rto", resolution_seconds: 20 },
      { ...item, outcome: "reattempt", uncertain: true },
    ],
    "language",
  );
  assert.deepEqual(groups, [
    {
      name: "en",
      title: "English",
      total: 3,
      replied: 1,
      recovered: 1,
      rate: 33.3,
      review: 1,
    },
  ]);
  assert.deepEqual(groupBy([], "brand"), []);
});
test("aggregate CSV excludes shipment identifiers and escapes formulas and quotes", () => {
  for (const marker of ["=", "+", "-", "@", "＝"]) {
    const groups = groupBy(
      [{ ...item, brand: "\t " + marker + 'x,"quoted"\n' }],
      "brand",
    );
    const report = reportCSV(groups, "brand", true);
    assert.ok(report.includes('"Sample","\'' + marker + 'x,""quoted"""'));
    assert.doesNotMatch(report, /secret-awb|do-not-export/);
    assert.equal(report.trim().split("\n").length, 2);
  }
});
