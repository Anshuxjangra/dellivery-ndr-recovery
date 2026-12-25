import { priority } from "./operations";
import { useState, useRef, useEffect } from "react";
import {
  ArrowLeft,
  ExternalLink,
  UserRoundCheck,
  Send,
  ShieldCheck,
  History,
  MessageSquare,
  Box,
  Bot,
  FlaskConical,
} from "lucide-react";
import {
  api,
  issue,
  label,
  time,
  day,
  isOpen,
  type Item,
  type Thread,
} from "./data";

export function useFeed<T>(
  path: string,
  token: string,
  initial: T,
  delay: number,
) {
  const [data, set] = useState(initial),
    [error, warn] = useState(""),
    [stamp, mark] = useState(Date.now());
  const request = useRef<AbortController | null>(null);
  async function load(force = true) {
    if (!path || (!force && (document.hidden || request.current))) return;
    request.current?.abort();
    const c = new AbortController();
    request.current = c;
    try {
      const result = await api<T>(path, token, undefined, c.signal);
      if (!c.signal.aborted) {
        set(result);
        warn("");
        mark(Date.now());
      }
    } catch (e) {
      if (!c.signal.aborted) warn(issue(e));
    } finally {
      if (request.current === c) request.current = null;
    }
  }
  useEffect(() => {
    if (!path) return;
    void load();
    const timer = setInterval(() => load(false), delay);
    return () => {
      clearInterval(timer);
      request.current?.abort();
    };
  }, [path, token]);
  return { data, error, load, stamp };
}

export function Conversation({
  id,
  token = "",
  item,
  fixture,
  refresh,
  back,
  practice,
}: {
  id: string;
  token?: string;
  item?: Item;
  fixture?: Thread;
  refresh?: () => void;
  back?: () => void;
  practice?: () => void;
}) {
  const customer = !item;
  const path = (customer ? "chat/" : "ops/threads/") + encodeURIComponent(id);
  const { data, error, load } = useFeed<Thread>(
    fixture ? "" : path,
    token,
    fixture || { events: [], status: "" },
    4500,
  );
  const [busy, wait] = useState(false),
    [note, report] = useState(""),
    [value, edit] = useState("");
  const stream = useRef<HTMLDivElement>(null);
  const messages = data.events.filter((e) =>
    ["inbound_received", "outbound_sent"].includes(e.event),
  );
  useEffect(() => {
    const el = stream.current;
    if (el && !fixture) el.scrollTop = el.scrollHeight;
  }, [messages.length]);
  async function act(action: string) {
    if (busy || fixture) return;
    wait(true);
    report("");
    try {
      const result = await api<{ remaining?: number }>(
        path + "/" + action,
        token,
        action === "messages" ? { text: value.trim() } : {},
      );
      if (action === "verify")
        report(
          result.remaining
            ? "Still uncertain. Check with dispatch before making changes."
            : "Verified against the TMS.",
        );
      edit("");
    } catch (e) {
      report(issue(e));
    } finally {
      await load();
      refresh?.();
      wait(false);
    }
  }
  const open = isOpen(data.status);
  const task = item && priority(item);
  return (
    <>
      <section className="conversation">
        <header>
          <button
            onClick={back}
            className="back icon"
            hidden={customer}
            aria-label="Back to queue"
          >
            <ArrowLeft />
          </button>
          <span className="tile">{customer ? <Box /> : <MessageSquare />}</span>
          <div className="grow">
            <b>{item?.awb || "Dellivery"}</b>
            <small>
              {item?.brand || "Delivery support"} ·{" "}
              {data.status ? label(data.status) : "Connecting…"}
            </small>
          </div>
          {item && !fixture && (
            <>
              <a
                href={"/#chat/" + id}
                target="_blank"
                rel="noreferrer"
                title="Open customer chat"
              >
                Open chat <ExternalLink />
              </a>
              {open && (
                <button disabled={busy} onClick={() => act("takeover")}>
                  <UserRoundCheck />
                  Take over
                </button>
              )}
            </>
          )}
          {fixture && <span className="pill">Sample</span>}
        </header>
        {task && !item?.uncertain && (
          <div className="nextStep">
            <strong>{task.tag}</strong> {task.action}
          </div>
        )}
        {item?.uncertain && (
          <div className="notice">
            Unverified write. Check dispatch before retrying.{" "}
            {!fixture && (
              <button onClick={() => act("verify")} disabled={busy}>
                Verify
              </button>
            )}
          </div>
        )}
        <div className="stream" ref={stream} role="log">
          {messages.map((m, i) => {
            const inbound = m.event === "inbound_received";
            const desk =
              data.events[data.events.indexOf(m) - 1]?.event === "desk_reply";
            return (
              <div className="turn" key={i}>
                {(!i || day(messages[i - 1].at) !== day(m.at)) && (
                  <div className="date">{day(m.at)} · IST</div>
                )}
                <div
                  className={"bubble " + (inbound === customer ? "own" : "")}
                >
                  <strong>
                    {inbound
                      ? customer
                        ? "You"
                        : "Customer"
                      : desk
                        ? "Support desk"
                        : "Dellivery assistant"}
                  </strong>
                  {m.body}
                  <small>{time(m.at)}</small>
                </div>
              </div>
            );
          })}
        </div>
        {(error || note) && <p role="status">{error || note}</p>}
        {!fixture &&
        (customer
          ? open ||
            data.status === "human" ||
            data.status === "resolved" ||
            data.status === "closed"
          : data.status === "human") ? (
          <form
            className="composer"
            onSubmit={(e) => {
              e.preventDefault();
              if (value.trim()) act("messages");
            }}
          >
            <input
              aria-label="Message"
              placeholder={customer ? "Type a message" : "Reply as desk agent"}
              value={value}
              maxLength={1200}
              disabled={busy}
              onChange={(e) => edit(e.target.value)}
            />
            <button
              className="primary"
              disabled={busy || !value.trim()}
              aria-label="Send"
            >
              <Send />
            </button>
          </form>
        ) : (
          <footer>
            {fixture ? (
              <button onClick={practice}>
                <FlaskConical />
                Try this scenario
              </button>
            ) : (
              <>
                <Bot />
                {data.status === "human"
                  ? "Desk owns this case"
                  : open
                    ? "Automation active · takeover pauses replies"
                    : data.status === "opted_out"
                      ? "Opted out"
                      : data.status
                        ? "Automation paused"
                        : "Connecting…"}
              </>
            )}
          </footer>
        )}
      </section>
      {item && (
        <aside>
          <h3>
            <Box />
            Shipment details
          </h3>
          <dl>
            {Object.entries({
              "Failure reason": label(item.reason),
              Language: label(item.language),
              Received: day(item.created) + " · " + time(item.created),
              Outcome: item.outcome ? label(item.outcome) : "Pending",
              Reminder: item.reminder_sent ? "Sent" : "Not sent",
            }).map(([k, v]) => (
              <div key={k}>
                <dt>{k}</dt>
                <dd>{v}</dd>
              </div>
            ))}
          </dl>
          <h3>
            <History />
            Timeline <small>IST</small>
          </h3>
          <ol>
            {data.events
              .slice()
              .reverse()
              .map((e, i) => (
                <li key={i}>
                  {e.event === "pii_masked" ? <ShieldCheck /> : <span />}
                  {label(e.event)}
                  <small title={day(e.at)}>{time(e.at)}</small>
                </li>
              ))}
          </ol>
        </aside>
      )}
    </>
  );
}
