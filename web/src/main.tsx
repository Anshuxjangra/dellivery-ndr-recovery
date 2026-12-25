import { useState, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  Inbox,
  ChartNoAxesCombined,
  PlayCircle,
  Search,
  Clock3,
  MessageCircle,
  CheckCheck,
  PackageCheck,
  FlaskConical,
  LogOut,
  Plus,
  LogIn,
  X,
} from "lucide-react";
import "@fontsource-variable/inter";
import "./style.css";
import "./tour.css";
import { Demo } from "./Demo";
import { Insights, summary } from "./Insights";
import { Brand, Login, Practice, ImportCase, Modal } from "./Shell";
import { Conversation, useFeed } from "./Conversation";
import {
  label,
  age,
  needsReview,
  overdue,
  time,
  type Item,
  type Queue,
} from "./data";
import { priority, prioritized } from "./operations";
import { samples } from "./samples";
const params = new URLSearchParams(location.search);
const chat = location.hash.startsWith("#chat/") ? location.hash.slice(6) : "";
const fields = ["status", "reason", "brand", "language"] as const;
function Cards({ items }: { items: Item[] }) {
  const { metrics: m, recovered, resolved } = summary(items);
  const times = resolved
    .map((x) => x.resolution_seconds!)
    .sort((a, b) => a - b);
  const median =
    (times[Math.floor(times.length / 2)] +
      times[Math.ceil(times.length / 2) - 1]) /
    120;
  const cards = [
    [
      "Contacted",
      m.contacted,
      items.filter((x) => x.replied).length + " replied",
      MessageCircle,
    ],
    [
      "Resolved",
      m.resolved,
      items.filter(needsReview).length + " need review",
      CheckCheck,
    ],
    ["Rescued", m.rescued_pct, recovered + " recovery actions", PackageCheck],
    [
      "Avg. resolution",
      m.avg_time_to_resolve,
      times.length ? "Median " + Math.round(median) + " min" : "No resolutions",
      Clock3,
    ],
  ] as const;
  return (
    <div className="metrics">
      {cards.map(([title, n, detail, Icon]) => (
        <section key={title}>
          <span className="tile">
            <Icon />
          </span>
          <div>
            <small>{title}</small>
            <strong>{n}</strong>
            <small>{detail}</small>
          </div>
        </section>
      ))}
    </div>
  );
}
function Desk({
  token,
  initial,
  session,
}: {
  token: string;
  initial: Queue;
  session: (key: string, q: Queue) => void;
}) {
  const live = !!token;
  const { data, error, load, stamp } = useFeed<Queue>(
    live ? "ops/queue" : "",
    token,
    initial,
    12000,
  );
  const [modal, show] = useState(!live && params.has("login") ? "login" : ""),
    [selected, pick] = useState(""),
    [detail, enter] = useState(false),
    [view, tab] = useState<"queue" | "insights" | "tour">(
      params.has("demo") ? "tour" : "queue",
    ),
    [visited, visit] = useState(params.has("demo")),
    [limit, more] = useState(40);
  const insights = view === "insights";
  const tour = view === "tour";
  const [filters, set] = useState<Record<string, string>>({});
  const search = useRef<HTMLInputElement>(null);
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if (
        !tour &&
        !modal &&
        e.key === "/" &&
        !(e.target instanceof HTMLInputElement)
      ) {
        e.preventDefault();
        search.current?.focus();
      }
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [modal, tour]);
  function change(k = "", v = "") {
    set(k ? { ...filters, [k]: v } : {});
    pick("");
    enter(false);
    more(40);
  }
  const base = data.items.filter(
    (x) =>
      fields.every((k) => !filters[k] || x[k] === filters[k]) &&
      [x.awb, x.brand].some((y) =>
        y.toLowerCase().includes(filters.q?.trim().toLowerCase() || ""),
      ),
  );
  const queues = [
    ["", "All", base],
    ["priority", "Priority", prioritized(base)],
    ["review", "Needs review", prioritized(base.filter(needsReview))],
    ["late", "Open >2h", base.filter(overdue)],
    ["uncertain", "Verify", base.filter((x) => x.uncertain)],
  ] as const;
  const rows = queues.find(([k]) => k === (filters.review || ""))![2];
  const item = rows.find((x) => x.id === selected) || rows[0];
  useEffect(() => {
    if (item?.id !== selected) {
      pick(item?.id || "");
      enter(false);
    }
  }, [item?.id, selected]);
  const close = () => show("");
  return (
    <>
      <nav>
        <Brand />
        <div className="tabs">
          <button aria-pressed={view === "queue"} onClick={() => tab("queue")}>
            <Inbox />
            Queue
          </button>
          <button aria-pressed={insights} onClick={() => tab("insights")}>
            <ChartNoAxesCombined />
            Insights
          </button>
          <button
            aria-pressed={tour}
            onClick={() => {
              visit(true);
              tab("tour");
            }}
          >
            <PlayCircle />
            Walkthrough
          </button>
        </div>
        <span className={"pill " + (live && !error ? "resolved" : "waiting")}>
          {live
            ? error
              ? "Offline"
              : "Live · " + time(new Date(stamp).toISOString()) + " IST"
            : "Sample data"}
        </span>
        {live ? (
          <button onClick={() => session("", { items: samples })}>
            <LogOut />
            Sign out
          </button>
        ) : (
          <button onClick={() => show("login")}>
            <LogIn />
            Ops sign in
          </button>
        )}
      </nav>
      {visited && <Demo active={tour} />}
      <main hidden={tour}>
        <div className="row heading">
          <div>
            <h1>{insights ? "Recovery insights" : "Recovery desk"}</h1>
            <p>
              {live
                ? "Non-delivery reports · Times in IST"
                : "Explore fictional shipments or start a private practice chat."}
            </p>
          </div>
          <button
            className="primary"
            onClick={() => show(live ? "import" : "practice")}
          >
            {live ? (
              <>
                <Plus />
                Open shipment
              </>
            ) : (
              <>
                <FlaskConical />
                Try a conversation
              </>
            )}
          </button>
        </div>
        {error && (
          <p role="alert">
            Showing last available queue. {error}{" "}
            <button onClick={() => load()}>Refresh</button>
          </p>
        )}
        <Cards items={rows} />
        {live && (
          <div className="pulse" role="status">
            <b>{error ? "Queue offline · last snapshot" : "Queue connected"}</b>
            <span>
              All shipments · TMS activity on this server · last 15 min, up to
              500 requests
            </span>
            {data.traffic?.requests ? (
              <>
                <strong>{data.traffic.requests} calls</strong>
                <strong className={data.traffic.failures ? "alarm" : ""}>
                  {data.traffic.failures} failed or timed out
                </strong>
                <strong className={data.traffic.limited ? "alarm" : ""}>
                  {data.traffic.limited} rate limited
                </strong>
              </>
            ) : (
              "No recent requests"
            )}
          </div>
        )}
        <div className="filters">
          <div className="field">
            <Search />
            <input
              ref={search}
              placeholder="Search AWB or brand"
              aria-label="Search AWB or brand"
              value={filters.q || ""}
              onChange={(e) => change("q", e.target.value)}
            />
            <kbd>/</kbd>
          </div>
          {fields.map((k) => (
            <select
              aria-label={k}
              key={k}
              value={filters[k] || ""}
              onChange={(e) => change(k, e.target.value)}
            >
              <option value="">
                All {k === "status" ? "statuses" : k + "s"}
              </option>
              {[...new Set(data.items.map((x) => x[k]))].sort().map((v) => (
                <option key={v} value={v}>
                  {k === "brand" ? v : label(v)}
                </option>
              ))}
            </select>
          ))}
          {Object.values(filters).some(Boolean) && (
            <button onClick={() => change()}>
              <X />
              Clear
            </button>
          )}
        </div>
        <div className="segments">
          {queues.map(
            ([k, title, list]) =>
              (k !== "uncertain" || list.length || filters.review === k) && (
                <button
                  key={k}
                  aria-pressed={(filters.review || "") === k}
                  onClick={() => change("review", k)}
                >
                  {title} <b>{list.length}</b>
                </button>
              ),
          )}
        </div>
        <div hidden={!insights}>
          <Insights
            sample={!live}
            items={rows}
            select={(k, v) => {
              change(k, v);
              tab("queue");
            }}
          />
        </div>
        <div hidden={insights}>
          {filters.review === "priority" && (
            <p className="orderNote">
              Verify uncertain writes first, then check delayed writes, customer
              replies, desk handoffs and cases open over two hours. Oldest
              update first within each group.
            </p>
          )}
          {!item ? (
            <section className="empty">
              <Inbox />
              <h2>
                {data.items.length
                  ? "No matching shipments"
                  : "No shipments yet"}
              </h2>
              <button
                onClick={() => (data.items.length ? change() : show("import"))}
              >
                {data.items.length ? "Clear filters" : "Open shipment"}
              </button>
            </section>
          ) : (
            <div className={"board " + (detail ? "detail" : "")}>
              <section className="queue" aria-label="Shipment queue">
                {rows.slice(0, limit).map((x) => (
                  <button
                    key={x.id}
                    aria-pressed={item.id === x.id}
                    onClick={() => {
                      pick(x.id);
                      enter(true);
                    }}
                  >
                    <div className="row">
                      <b>{x.awb}</b>
                      <small>{age(x.updated)} ago</small>
                    </div>
                    <div className="row">
                      <span>{x.brand}</span>
                      <span
                        className={"pill " + (x.uncertain ? "human" : x.status)}
                      >
                        {label(x.uncertain ? "uncertain" : x.status)}
                      </span>
                    </div>
                    <small>
                      {label(x.reason)} · {label(x.language)}{" "}
                      {priority(x) && (
                        <b className="attention"> · {priority(x)?.tag}</b>
                      )}
                    </small>
                  </button>
                ))}
                {rows.length > limit && (
                  <button onClick={() => more(limit + 40)}>Load more</button>
                )}
              </section>
              <Conversation
                key={item.id}
                id={item.id}
                item={item}
                token={token}
                fixture={
                  live ? undefined : samples.find((x) => x.id === item.id)
                }
                refresh={() => load()}
                back={() => enter(false)}
                practice={() => show("practice")}
              />
            </div>
          )}
        </div>
      </main>
      {modal && (
        <Modal
          title={
            modal === "login"
              ? "Ops sign in"
              : modal === "import"
                ? "Open shipment"
                : "Practice conversation"
          }
          close={close}
        >
          {modal === "login" ? (
            <Login done={session} />
          ) : modal === "import" ? (
            <ImportCase
              done={async (id) => {
                await load();
                change();
                pick(id);
                enter(true);
                tab("queue");
                close();
              }}
            />
          ) : (
            <Practice
              initial={item?.language || "en"}
              reason={item?.reason || "CUSTOMER_NOT_REACHABLE"}
            />
          )}
        </Modal>
      )}
    </>
  );
}
function App() {
  const [session, set] = useState({
    token: "",
    initial: { items: samples } as Queue,
  });
  return (
    <Desk
      key={session.token ? "live" : "sample"}
      {...session}
      session={(token, initial) => set({ token, initial })}
    />
  );
}
createRoot(document.getElementById("root")!).render(
  chat ? (
    <div className="phone">
      <Conversation id={chat} />
    </div>
  ) : (
    <App />
  ),
);
