import { useState, useRef, useEffect, type ReactNode } from "react";
import {
  Box,
  Eye,
  EyeOff,
  X,
  ArrowRight,
  LockKeyhole,
  FlaskConical,
} from "lucide-react";
import { api, issue, languages, reasons, type Queue } from "./data";
export function Brand() {
  return (
    <a className="brand" href="/" aria-label="Dellivery home">
      <span>
        <Box size={22} strokeWidth={2.1} />
      </span>
      Dellivery
    </a>
  );
}
export function Modal({
  title,
  children,
  close,
}: {
  title: string;
  children: ReactNode;
  close: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = ref.current!;
    d.showModal();
    return () => d.close();
  }, []);
  return (
    <dialog
      aria-label={title}
      ref={ref}
      onCancel={close}
      onClick={(e) => {
        if (e.currentTarget === e.target) close();
      }}
    >
      <div className="dialogBody">
        <div className="row">
          <h2>{title}</h2>
          <button className="icon" aria-label="Close" onClick={close}>
            <X />
          </button>
        </div>
        {children}
      </div>
    </dialog>
  );
}
export function Login({
  done,
}: {
  done: (token: string, queue: Queue) => void;
}) {
  const [draft, set] = useState(""),
    [reveal, toggle] = useState(false),
    [busy, wait] = useState(false),
    [warning, warn] = useState("");
  async function login() {
    wait(true);
    warn("");
    try {
      const token = draft.trim();
      const data = await api<Queue>("ops/queue", token);
      done(token, data);
    } catch (e) {
      warn(issue(e));
    } finally {
      wait(false);
    }
  }
  return (
    <form
      className="stack"
      onSubmit={(e) => {
        e.preventDefault();
        login();
      }}
    >
      <p>
        Use your operator token to access the live shipment queue. Sample cases
        stay separate.
      </p>
      <label>
        Ops access token
        <div className="field">
          <LockKeyhole />
          <input
            required
            aria-label="Access token"
            autoComplete="off"
            value={draft}
            onChange={(e) => set(e.target.value)}
            type={reveal ? "text" : "password"}
            placeholder="Enter access token"
          />
          <button
            className="icon"
            type="button"
            aria-label={reveal ? "Hide token" : "Show token"}
            onClick={() => toggle(!reveal)}
          >
            {reveal ? <EyeOff /> : <Eye />}
          </button>
        </div>
      </label>
      {warning && <p role="alert">{warning}</p>}
      <button className="primary" disabled={!draft.trim() || busy}>
        {busy ? "Signing in…" : "Sign in"}
        <ArrowRight />
      </button>
    </form>
  );
}
export function ImportCase({ done }: { done: (id: string) => void }) {
  const [awb, set] = useState(""),
    [key, edit] = useState(""),
    [busy, wait] = useState(false),
    [warning, warn] = useState("");
  async function create() {
    wait(true);
    warn("");
    try {
      const r = await api<{ conversation_id: string }>(
        "eval/conversations",
        "",
        { awb: awb.trim(), tms_api_key: key.trim() },
      );
      done(r.conversation_id);
    } catch (e) {
      warn(issue(e));
    } finally {
      wait(false);
    }
  }
  return (
    <form
      className="stack"
      onSubmit={(e) => {
        e.preventDefault();
        create();
      }}
    >
      <p>
        Open a shipment from the competition TMS sandbox. An existing thread
        will be reused. Confirmed actions change sandbox records.
      </p>
      <label>
        Air waybill
        <input
          required
          placeholder="Shipment AWB"
          maxLength={80}
          value={awb}
          onChange={(e) => set(e.target.value)}
        />
      </label>
      <label>
        TMS sandbox key
        <input
          type="password"
          autoComplete="off"
          required
          placeholder="Tenant API key"
          maxLength={500}
          value={key}
          onChange={(e) => edit(e.target.value)}
        />
      </label>
      {warning && <p role="alert">{warning}</p>}
      <button disabled={busy} className="primary">
        {busy ? "Looking up shipment…" : "Open shipment"}
        <ArrowRight />
      </button>
    </form>
  );
}
type Result = {
  message: string;
  cursor: string;
  status: string;
  events: string[];
  outcome?: string;
};
export function Practice({
  initial,
  reason: startingReason,
}: {
  initial: string;
  reason: string;
}) {
  const [language, change] = useState(initial),
    [reason, select] = useState(
      startingReason in reasons ? startingReason : "CUSTOMER_NOT_REACHABLE",
    ),
    [state, set] = useState<Result>(),
    [messages, append] = useState<{ text: string; own: boolean }[]>([]),
    [input, edit] = useState(""),
    [busy, wait] = useState(false),
    [error, warn] = useState("");
  const feed = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (feed.current) feed.current.scrollTop = feed.current.scrollHeight;
  }, [messages]);
  async function turn(text?: string) {
    if (busy) return;
    wait(true);
    warn("");
    try {
      const r = await api<Result>(
        "preview",
        "",
        text ? { text, cursor: state?.cursor } : { reason, language },
      );
      set(r);
      append((old) => [
        ...old,
        ...(text ? [{ text, own: true }] : []),
        ...(r.message ? [{ text: r.message, own: false }] : []),
      ]);
      edit("");
    } catch (e) {
      warn(issue(e));
    } finally {
      wait(false);
    }
  }
  const ended =
    state &&
    ["human", "opted_out", "closed", "resolved"].includes(state.status);
  return (
    <div className="stack">
      <p className="hint">
        <FlaskConical />
        Sample data only. No messages or bookings leave this simulation.
      </p>
      {!state ? (
        <>
          <label>
            Failure reason
            <select value={reason} onChange={(e) => select(e.target.value)}>
              {Object.entries(reasons).map(([k, v]) => (
                <option key={k} value={k}>
                  {v}
                </option>
              ))}
            </select>
          </label>
          <label>
            Opening language
            <select value={language} onChange={(e) => change(e.target.value)}>
              {Object.entries(languages).map(([k, v]) => (
                <option key={k} value={k}>
                  {v}
                </option>
              ))}
            </select>
          </label>
          <button className="primary" disabled={busy} onClick={() => turn()}>
            {busy ? "Starting…" : "Start conversation"}
            <ArrowRight />
          </button>
        </>
      ) : (
        <>
          <div className="stream test" role="log" ref={feed}>
            {messages.map((m, i) => (
              <div key={i} className={"bubble " + (m.own ? "own" : "")}>
                {m.text}
              </div>
            ))}
          </div>
          {state.events.some((e) => e.startsWith("minilm_")) && (
            <small>
              Local model ·{" "}
              {state.events.find((e) => e.startsWith("minilm_"))?.slice(7)}
            </small>
          )}
          {ended ? (
            <b role="status">
              {state.status === "human"
                ? "Handed to the desk"
                : state.status === "opted_out"
                  ? "Opted out · contact blocked"
                  : state.outcome
                    ? "Simulation complete · " + state.outcome
                    : "Conversation closed"}
            </b>
          ) : (
            <>
              {reason === "ADDRESS_ISSUE" && (
                <small>
                  Try Flat 8, Demo Lane, near Park, 110016. Only this PIN is
                  enabled here.
                </small>
              )}
              <form
                className="composer"
                onSubmit={(e) => {
                  e.preventDefault();
                  if (input.trim()) turn(input.trim());
                }}
              >
                <input
                  aria-label="Customer message"
                  placeholder="Type as the customer"
                  maxLength={500}
                  disabled={busy}
                  value={input}
                  onChange={(e) => edit(e.target.value)}
                />
                <button className="primary" disabled={busy || !input.trim()}>
                  Send
                </button>
              </form>
            </>
          )}
          <button
            disabled={busy}
            onClick={() => {
              set(undefined);
              append([]);
              edit("");
              warn("");
            }}
          >
            Start over
          </button>
        </>
      )}
      {error && <p role="alert">{error}</p>}
    </div>
  );
}
