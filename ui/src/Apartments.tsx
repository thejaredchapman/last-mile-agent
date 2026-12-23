import {useLanguage} from "./language";
import { useEffect, useState, type FormEvent } from "react";

import { Badge } from "./Tickets";

type Plan = {
  priority: string;
  tags: string[];
  resident_reply: string;
  staff_note: string;
};

const examples = [
  ["Plumbing", "My kitchen sink is leaking."],
  ["Heating", "There is no heat in my apartment."],
  ["Payment status", "Did my rent payment go through?"],
  ["Payment problem", "My card was declined. How do I update it?"],
  ["Refund request", "Can I get a rent refund?"],
];

function Message({ text, staff = false }: { text: string; staff?: boolean }) {
const {tr}=useLanguage();

  const pattern = staff
    ? /(https:\/\/dashboard\.stripe\.com\/test\/payments\/pi_[A-Za-z0-9]+)/
    : /(https:\/\/billing\.stripe\.com\/p\/login\/test_[A-Za-z0-9]+)/;
  return (
    <>
      {text.split(pattern).map((part, i) =>
        i % 2 ? (
          <a key={i} href={part} target="_blank" rel="noreferrer">
            {tr(staff ? "View payment in Stripe" : "Open Stripe Customer Portal")}
          </a>
        ) : (
          part
        ),
      )}
    </>
  );
}

export function Apartments() {
const {tr}=useLanguage();

  const [refs, setRefs] = useState<string[]>([]);
  const [reference, setReference] = useState("");
  const [issue, setIssue] = useState("");
  const [plan, setPlan] = useState<Plan>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    fetch("/api/references")
      .then((r) => {
        if (!r.ok) throw new Error();
        return r.json();
      })
      .then(setRefs)
      .catch(() =>
        setError("Could not load payment references. Start the local app with make ui."),
      );
  }, []);

  function edit(text: string) {
    setIssue(text);
    setPlan(undefined);
    setError("");
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setPlan(undefined);
    setError("");
    try {
      const result = await fetch("/api/plan", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Portal": "1" },
        body: JSON.stringify({ description: issue, resident_ref: reference }),
      });
      if (!result.ok) throw new Error();
      setPlan(await result.json());
    } catch {
      setError("Could not prepare a response. Check the local server and try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="apartments">
      <div className="explorer">
        <aside className="panel inbox">
          <h2>{tr("Quick examples")}</h2>
          <ul className="list">
            {examples.map(([name, text], index) => (
              <li key={name}>
                <button
                  className="row"
                  disabled={busy}
                  aria-current={issue === text}
                  onClick={() => {
                    edit(text);
                    if (matchMedia("(max-width: 900px)").matches) {
                      document
                        .querySelector(".apartments form")
                        ?.scrollIntoView({ block: "center" });
                    }
                  }}
                >
                  <Badge name={index === 0 ? "plumbing" : index === 1 ? "hvac" : "payment"} />
                  <span className="rowText">
                    <strong>{tr(name)}</strong>
                    <small>{text}</small>
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </aside>
        <article className="panel detail">
          <h2>{tr("New request")}</h2>
          <p className="muted">{tr("Use fictional details. This preview doesn’t send messages or schedule visits.")}</p>
          <form onSubmit={submit}>
            <label>{tr("Payment reference")}{" "}<select
                value={reference}
                disabled={busy}
                onChange={(e) => {
                  setReference(e.target.value);
                  edit(issue);
                }}
              >
                <option value="">{tr("No payment lookup")}</option>
                {refs.map((ref) => (
                  <option key={ref}>{ref}</option>
                ))}
              </select>
            </label>
            <label>{tr("Resident request")}{" "}<textarea
                rows={3}
                required
                maxLength={2000}
                value={issue}
                disabled={busy}
                placeholder={tr("Leave out card numbers and bank details.")}
                onChange={(e) => edit(e.target.value)}
              />
            </label>
            <div className="controls">
              <button className="primary" disabled={busy || !issue.trim()}>
                {tr(busy ? "Checking…" : "Prepare response")}
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() => {
                  setReference("");
                  edit("");
                }}
              >{tr("Clear")}</button>
            </div>
          </form>
          {error && <p role="alert">{tr(error)}</p>}
          <div aria-live="polite">
            {plan && (
              <>
                <section className="response">
                  <h3>{tr("Resident reply")}</h3>
                  <blockquote>
                    <Message text={plan.resident_reply} />
                  </blockquote>
                </section>
                <h3 style={{ marginTop: 24 }}>{tr("Staff only")}</h3>
                <p>
                  <strong>{tr("Priority")}</strong> · {tr(plan.priority)}
                </p>
                <p>
                  <Message text={plan.staff_note} staff />
                </p>
                <p className="code">
                  {plan.tags.map((tag) => tag.replaceAll("_", " ")).join(" · ")}
                </p>
              </>
            )}
          </div>
        </article>
      </div>
    </section>
  );
}
