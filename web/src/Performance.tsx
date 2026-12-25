import { useState } from "react";
import { Download, ArrowUpRight, ChartColumn } from "lucide-react";
import { type Item } from "./data";
import { type Dimension, groupBy, reportCSV } from "./operations";

export function Performance({
  items,
  select,
  sample,
}: {
  items: Item[];
  select: (key: string, value: string) => void;
  sample: boolean;
}) {
  const [key, group] = useState<Dimension>("brand");
  const groups = groupBy(items, key);
  function download() {
    const url = URL.createObjectURL(
      new Blob([reportCSV(groups, key, sample)], {
        type: "text/csv;charset=utf-8",
      }),
    );
    const a = document.createElement("a");
    a.href = url;
    a.download =
      "recovery-" + (sample ? "sample" : "live") + "-" + key + ".csv";
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  return (
    <section className="performance">
      <div className="row">
        <h2>
          <ChartColumn /> Recovery by {key}
        </h2>
        <button onClick={download} disabled={!items.length}>
          <Download />
          Export CSV
        </button>
      </div>
      <div className="segments">
        {(["brand", "language", "reason"] as const).map((d) => (
          <button key={d} aria-pressed={key === d} onClick={() => group(d)}>
            {d[0].toUpperCase() + d.slice(1)}
          </button>
        ))}
      </div>
      <small>
        {sample ? "Sample cases" : "Live cases"} · Select a group to inspect its
        queue. Rates count recovery actions per contacted shipment. Delivery is
        still unverified.
      </small>
      <div className="tableWrap">
        <table>
          <thead>
            <tr>
              <th scope="col">Group</th>
              <th>Contacted</th>
              <th>Replied</th>
              <th>Actions</th>
              <th>Recovery</th>
              <th>Review</th>
            </tr>
          </thead>
          <tbody>
            {groups.map((g) => (
              <tr key={g.name}>
                <th scope="row">
                  <button onClick={() => select(key, g.name)}>
                    {g.title}
                    <ArrowUpRight />
                  </button>
                </th>
                <td>{g.total}</td>
                <td>{g.replied}</td>
                <td>{g.recovered}</td>
                <td>
                  <progress
                    aria-label={g.title + " recovery rate"}
                    max={100}
                    value={g.rate}
                  />{" "}
                  {g.rate}%
                </td>
                <td>{g.review > 0 ? <b>{g.review}</b> : 0}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {!groups.length && <p>No shipments match these filters.</p>}
    </section>
  );
}
