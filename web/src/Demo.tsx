import { useState, useEffect, useRef } from "react";

type Frame = {
  title: string;
  text: string;
  customer: boolean;
  writes: number;
  reads: number;
};
const cases = [
  [
    "retry",
    "Lost response",
    "Hinglish",
    "A customer changes morning to evening. Change the courier response to see how the same approval can lead to a booking or a desk review.",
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
export function Demo({ active }: { active: boolean }) {
  const [selected, choose] = useState(
      new URLSearchParams(location.search).get("demo") === "intent" ? 4 : 0,
    ),
    [fault, simulate] = useState("saved"),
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
    fetch(
      "/api/demo/" +
        cases[selected][0] +
        (selected === 0 ? "?fault=" + fault : ""),
      {
        signal: AbortSignal.any([
          controller.signal,
          AbortSignal.timeout(90000),
        ]),
      },
    )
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
  }, [selected, fault]);
  useEffect(() => {
    if (stream.current) stream.current.scrollTop = stream.current.scrollHeight;
    if (!active || end) play(false);
    if (!active || !playing || end) return;
    const timer = setTimeout(() => jump((n) => n + 1), 2300);
    return () => clearTimeout(timer);
  }, [active, playing, step, end]);
  return (
    <main className="demo" hidden={!active}>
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
          {selected === 0 && (
            <label className="fault">
              Simulated courier response
              <select
                value={fault}
                onChange={(e) => {
                  play(false);
                  jump(0);
                  show([]);
                  simulate(e.target.value);
                }}
              >
                <option value="normal">Booking acknowledged</option>
                <option value="saved">Response lost · slot matches</option>
                <option value="conflict">Response lost · slot conflicts</option>
                <option value="blocked">Response lost · read denied</option>
              </select>
            </label>
          )}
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
                <small>Write calls</small>
                <b>{current.writes}</b>
                <small>Verification reads</small>
                <strong>{current.reads}</strong>
              </div>
              {selected === 0 && (
                <button
                  className="jumpEnd"
                  disabled={end}
                  onClick={() => {
                    play(false);
                    jump(frames.length - 1);
                  }}
                >
                  Show outcome
                </button>
              )}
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
