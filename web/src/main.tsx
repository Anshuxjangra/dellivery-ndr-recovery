import { useState, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import "./style.css";
import { Demo } from "./Demo";
import { Insights, label, summary, type Item } from "./Insights";
type Entry = { event: string; at: string; body?: string };
type Thread = { events: Entry[]; status: string };
const chat = location.hash.startsWith("#chat/") ? location.hash.slice(6) : "";
const human = (s: string) =>
  s.startsWith("minilm_")
    ? "MiniLM · " + s.slice(7).replaceAll("-", " ")
    : s.toLowerCase().replaceAll("_", " ");
const time = (s: string) =>
  new Date(s).toLocaleTimeString("en-IN", {
    hour: "2-digit",
    minute: "2-digit",
  });
async function api(path: string, key: string, body?: object) {
  const r = await fetch("/api/" + path, {
    headers: {
      "Content-Type": "application/json",
      ...(key ? { Authorization: "Bearer " + key } : {}),
    },
    method: body ? "POST" : "GET",
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(240000),
  });
  if (!r.ok)
    throw Error(
      r.status === 401
        ? "Check your access token."
        : "Unable to complete request. Check the timeline before retrying.",
    );
  return r.json();
}
function Conversation({
  id,
  token,
  refresh,
  item,
}: {
  item?: Item;
  id: string;
  token: string;
  refresh?: () => void;
}) {
  const [data, set] = useState<Thread>({ events: [], status: "" }),
    [value, input] = useState(""),
    [error, warn] = useState(""),
    [busy, wait] = useState(false);
  const [reviewNote, report] = useState("");
  const bottom = useRef<HTMLDivElement>(null);
  const path = chat ? "chat/" + id : "ops/threads/" + id;
  async function load() {
    try {
      set(await api(path, token));
    } catch (e) {
      warn(String(e));
    }
  }
  useEffect(() => {
    load();
    const timer = setInterval(load, 4000);
    return () => clearInterval(timer);
  }, [id]);
  useEffect(() => {
    const stream = bottom.current?.parentElement;
    if (stream) stream.scrollTop = stream.scrollHeight;
  }, [data.events.length]);
  async function verify() {
    wait(true);
    try {
      const result = await api(path + "/verify", token, {});
      report(
        result.remaining
          ? "No match. Escalate to dispatch before making changes."
          : "Verified against the TMS.",
      );
      await load();
      refresh?.();
    } catch {
      report("Verification unavailable. No booking was sent.");
    } finally {
      wait(false);
    }
  }
  async function submit(send = false) {
    warn("");
    wait(true);
    try {
      await api(
        path + (send ? "/messages" : "/takeover"),
        token,
        send ? { text: value } : {},
      );
      input("");
      await load();
      refresh?.();
    } catch (e) {
      warn(String(e));
    } finally {
      wait(false);
    }
  }
  const open = ["waiting", "active", "confirming"].includes(data.status);
  return (
    <div className="split">
      <section className="conversation">
        <header>
          <div>
            <b>{chat ? "Dellivery" : "Conversation"}</b>
            <small>{chat ? "Delivery support" : human(data.status)}</small>
          </div>
          {!chat && (
            <>
              <a href={"/#chat/" + id} target="_blank" rel="noreferrer">
                Open chat ↗
              </a>
              <button disabled={!open || busy} onClick={() => submit()}>
                Take over
              </button>
            </>
          )}
        </header>
        {item && (
          <div className="threadInfo">
            <b>{item.brand}</b> · {item.awb} · {label(item.reason)}
            {item.outcome && " · " + label(item.outcome)}
          </div>
        )}
        {item?.uncertain && (
          <div className="verify">
            Unconfirmed TMS write{" "}
            <button type="button" disabled={busy} onClick={verify}>
              Verify only
            </button>
          </div>
        )}
        {reviewNote && (
          <div role="status" className="threadInfo">
            {reviewNote}
          </div>
        )}
        <div className="stream" role="log">
          {data.events
            .filter((e) =>
              ["inbound_received", "outbound_sent"].includes(e.event),
            )
            .map((e, i) => (
              <div
                key={i}
                className={
                  "bubble " +
                  ((e.event === "inbound_received") === !!chat ? "own" : "")
                }
              >
                {e.body}
                <small>{time(e.at)}</small>
              </div>
            ))}
          <div ref={bottom} />
        </div>
        {error && <p role="alert">{error}</p>}
        {chat || data.status === "human" ? (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              submit(true);
            }}
          >
            <input
              aria-label="Message"
              disabled={busy || data.status === "opted_out"}
              value={value}
              maxLength={1200}
              onChange={(e) => input(e.target.value)}
              placeholder={
                data.status === "opted_out"
                  ? "Opted out"
                  : chat
                    ? "Type a message"
                    : "Reply as desk agent"
              }
            />
            <button disabled={busy || !value.trim()}>Send</button>
          </form>
        ) : (
          <footer>
            {data.status === "human"
              ? "Desk owns this case · automated replies paused"
              : open
                ? "Automation active · takeover pauses replies"
                : "Automation paused"}
          </footer>
        )}
      </section>
      {!chat && (
        <aside>
          <header>
            <b>Timeline</b>
          </header>
          <div className="track">
            {data.events.map((e, i) => (
              <div key={i}>
                <small>{time(e.at)}</small>
                {human(e.event)}
                {e.body &&
                  !["inbound_received", "outbound_sent"].includes(e.event) && (
                    <small>{e.body}</small>
                  )}
              </div>
            ))}
          </div>
        </aside>
      )}
    </div>
  );
}
const filters = ["status", "reason", "brand", "language"] as const;
function Desk() {
  const [token, auth] = useState(""),
    [draft, edit] = useState(""),
    [error, warn] = useState(""),
    [list, set] = useState<Item[]>([]),
    [analytics, show] = useState(false),
    [review, flag] = useState(""),
    [lastSync, sync] = useState(""),
    [selected, pick] = useState(""),
    [q, search] = useState(""),
    [f, filter] = useState<Record<string, string>>({});
  async function load(key: string) {
    try {
      const d = await api("ops/queue", key);
      set(d.items);
      pick((prev) => prev || d.items[0]?.id || "");
      sync(time(new Date().toISOString()));
      auth(key);
      edit("");
      warn("");
    } catch (e) {
      warn(String(e));
    }
  }
  useEffect(() => {
    if (token) {
      const timer = setInterval(() => load(token), 8000);
      return () => clearInterval(timer);
    }
  }, [token]);
  if (!token)
    return (
      <main className="login">
        <strong>
          Dellivery<span>.</span>
        </strong>
        <h1>Recovery desk</h1>
        <p>
          Review failed deliveries, follow customer replies and take over a
          case.
        </p>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            load(draft);
          }}
        >
          <input
            type="password"
            aria-label="Access token"
            placeholder="Ops access token"
            value={draft}
            onChange={(e) => edit(e.target.value)}
          />
          <button>Sign in</button>
        </form>
        {error && <p role="alert">{error}</p>}
        <div className="demoLink">
          <small>Exploring the pilot?</small>
          <a href="/?demo=1">Try five sample conversations →</a>
          <small>No sign-in or customer data needed.</small>
        </div>
      </main>
    );
  const matches = list.filter(
    (x) =>
      (!review || x.uncertain) &&
      filters.every((k) => !f[k] || f[k] === x[k]) &&
      x.awb.toLowerCase().includes(q.toLowerCase()),
  );
  const current = matches.find((x) => x.id === selected) || matches[0];
  const { metrics } = summary(matches);
  function select(key: string, value: string) {
    if (key === "review") flag(value);
    else filter({ ...f, [key]: value });
    pick("");
    show(false);
  }

  return (
    <main>
      <nav>
        <strong>
          Dellivery<span>.</span>
        </strong>{" "}
        <div className="tabs">
          <button aria-pressed={!analytics} onClick={() => show(false)}>
            Queue
          </button>
          <button aria-pressed={analytics} onClick={() => show(true)}>
            Insights
          </button>
        </div>
        <em>{error ? "Disconnected" : "● Updated " + lastSync}</em>
        <button onClick={() => location.reload()}>Sign out</button>
      </nav>
      {error && <p role="alert">{error}</p>}
      <div className="metrics">
        {[
          "Contacted",
          "Resolved",
          "Rescued · provisional",
          "Avg. resolution",
        ].map((k, i) => (
          <div key={k}>
            {k}
            <b>
              {
                [
                  metrics.contacted?.toLocaleString(),
                  metrics.resolved,
                  metrics.rescued_pct,
                  metrics.avg_time_to_resolve,
                ][i]
              }
            </b>
          </div>
        ))}
      </div>
      <div className="filters">
        <input
          placeholder="Search AWB"
          aria-label="Search AWB"
          value={q}
          onChange={(e) => search(e.target.value)}
        />
        {filters.map((k) => (
          <select
            key={k}
            aria-label={k}
            value={f[k] || ""}
            onChange={(e) => filter({ ...f, [k]: e.target.value })}
          >
            <option value="">
              All {k === "status" ? "statuses" : k + "s"}
            </option>
            {[...new Set(list.map((x) => x[k]))].sort().map((s) => (
              <option key={s} value={s}>
                {label(s)}
              </option>
            ))}
          </select>
        ))}
        <button
          className="reset"
          onClick={() => {
            filter({});
            flag("");
            search("");
            pick("");
          }}
        >
          Clear filters
        </button>
      </div>
      {review && (
        <button className="review" onClick={() => flag("")}>
          Uncertain writes ×
        </button>
      )}
      {analytics ? (
        <Insights
          items={matches}
          select={select}
          key={JSON.stringify([q, f, review])}
        />
      ) : (
        <div className="board">
          <section className="queue">
            <header>
              <b>Shipment queue</b>
              <small>{matches.length}</small>
            </header>
            <div>
              {matches.map((x) => (
                <button
                  className={x === current ? "selected" : ""}
                  key={x.id}
                  onClick={() => pick(x.id)}
                >
                  <small>
                    {x.awb} · {x.language}
                  </small>
                  <b>{x.brand}</b>
                  <i data-status={x.uncertain ? "uncertain" : x.status}>
                    {x.uncertain ? "Verify write" : human(x.status)}
                  </i>
                  <small>{label(x.reason)}</small>
                </button>
              ))}
            </div>
          </section>
          {current ? (
            <Conversation
              key={current.id}
              id={current.id}
              token={token}
              item={current}
              refresh={() => load(token)}
            />
          ) : (
            <section className="empty">
              <h2>
                {list.length
                  ? "No matching shipments"
                  : "Waiting for shipments"}
              </h2>
              <p>
                {list.length
                  ? "Try clearing the filters or checking the AWB."
                  : "Threads appear here after ingestion or an evaluation request."}
              </p>
              <a href="/?demo=1" target="_blank" rel="noreferrer">
                Explore sample conversations ↗
              </a>
            </section>
          )}
        </div>
      )}
    </main>
  );
}
createRoot(document.getElementById("root")!).render(
  new URLSearchParams(location.search).has("demo") ? (
    <Demo />
  ) : chat ? (
    <div className="phone">
      <Conversation id={chat} token="" />
    </div>
  ) : (
    <Desk />
  ),
);
