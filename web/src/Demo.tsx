import { useState, useEffect, useRef } from "react";

type Frame = { title: string; text: string; customer: boolean; writes: number };
const cases = [
  [
    "retry",
    "Lost response",
    "Hinglish",
    "A customer changes the slot. The courier system saves the booking but drops the response. Watch the verification step.",
  ],
  [
    "address",
    "Address repair",
    "हिन्दी",
    "A short PIN is corrected without asking for the entire address again.",
  ],
  [
    "prepaid",
    "Cash unavailable",
    "தமிழ்",
    "The customer requests a prepaid link. The desk records the request without claiming payment.",
  ],
  [
    "stop",
    "Contact withdrawn",
    "English",
    "The agent declines a discount request. STOP ends contact immediately.",
  ],
  [
    "intent",
    "Local AI",
    "English",
    "The customer mentions a debit card without saying prepaid. MiniLM interprets the request. Only an explicit yes can trigger the change.",
  ],
];
export function Demo() {
  const [selected, choose] = useState(
      new URLSearchParams(location.search).get("demo") === "intent" ? 4 : 0,
    ),
    [frames, show] = useState<Frame[]>([]),
    [step, jump] = useState(0),
    [playing, play] = useState(false),
    [error, warn] = useState(false);
  const stream = useRef<HTMLDivElement>(null);
  const current = frames[step],
    end = step === frames.length - 1;
  useEffect(() => {
    const controller = new AbortController();
    show([]);
    jump(0);
    warn(false);
    play(false);
    fetch("/api/demo/" + cases[selected][0], {
      signal: AbortSignal.any([controller.signal, AbortSignal.timeout(90000)]),
    })
      .then((r) => {
        if (!r.ok) throw Error();
        return r.json();
      })
      .then((data) => {
        if (!controller.signal.aborted) show(data);
      })
      .catch(() => {
        if (!controller.signal.aborted) warn(true);
      });
    return () => controller.abort();
  }, [selected]);
  useEffect(() => {
    if (stream.current) stream.current.scrollTop = stream.current.scrollHeight;
    if (end) play(false);
    if (!playing || end) return;
    const timer = setTimeout(() => jump((n) => n + 1), 2300);
    return () => clearTimeout(timer);
  }, [playing, step, end]);
  return (
    <main className="demo">
      <nav>
        <strong>
          Dellivery<span>.</span>
        </strong>
        <a href="/">Ops sign in ↗</a>
      </nav>
      <div className="demoLead">
        <div>
          <small>GUIDED WALKTHROUGH</small>
          <h1>Recover a delivery</h1>
        </div>
        <em>Simulated TMS · Sample data</em>
      </div>
      <div className="tour">
        <section className="scenarios">
          <h2>Choose a case</h2>
          {cases.map((c, i) => (
            <button
              key={c[0]}
              onClick={() => {
                if (selected !== i) show([]);
                play(false);
                jump(0);
                choose(i);
              }}
              aria-pressed={i === selected}
            >
              <small>
                0{i + 1} · {c[2]}
              </small>
              {c[1]}
            </button>
          ))}
        </section>
        <section className="sample">
          <header>
            <div>
              <b>Customer chat</b>
              <small>DEMO-01 · {cases[selected][2]}</small>
            </div>
            <i>{cases[selected][1]}</i>
          </header>
          <div className="stream" ref={stream} aria-live="polite">
            {!current &&
              (error
                ? "Unable to load. Try another case."
                : "Loading example…")}
            {frames.slice(0, step + 1).map((x, i) =>
              x.text ? (
                <div key={i} className={"bubble " + (x.customer ? "own" : "")}>
                  <small>{x.customer ? "Customer" : "Dellivery"}</small>
                  {x.text}
                </div>
              ) : (
                <div className="systemEvent" key={i}>
                  {x.title}
                </div>
              ),
            )}
          </div>
          <footer>
            <button
              disabled={!step}
              className="reset"
              onClick={() => {
                jump(step - 1);
                play(false);
              }}
            >
              Back
            </button>
            <button
              disabled={!current}
              onClick={() => {
                if (end) jump(0);
                play(!playing);
              }}
            >
              {end ? "Replay" : playing ? "Pause" : "Play"}
            </button>
            <button
              disabled={end || !current}
              onClick={() => {
                jump(step + 1);
                play(false);
              }}
            >
              Next →
            </button>
          </footer>
        </section>
        <section className="explain">
          <small>CASE 0{selected + 1}</small>
          <h2>{cases[selected][1]}</h2>
          <p>{cases[selected][3]}</p>
          {current && (
            <>
              <progress
                aria-label="Walkthrough progress"
                max={frames.length}
                value={step + 1}
              />
              <small>
                Step {step + 1} of {frames.length}
              </small>
              <h3>{current.title}</h3>
              <div className="count">
                <small>Simulated write calls</small>
                <b>{current.writes}</b>
              </div>
            </>
          )}
          <small>
            Fixed example date · 21 Dec 2026
            <br />
            No live shipment is changed.
          </small>
        </section>
      </div>
    </main>
  );
}
