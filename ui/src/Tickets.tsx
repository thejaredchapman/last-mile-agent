import { useEffect, useState } from "react";

type Step = {
  tool: string;
  details: Record<string, string | number>;
  allowed: boolean;
  note: string;
};

type Ticket = {
  id: string;
  split: string;
  scenario: string;
  handled: boolean;
  summary: string;
  reason_code: string | null;
  model_saw: { subject: string; body: string } | null;
  hidden: string[];
  steps: Step[];
  reply: string | null;
  expected: string;
  as_expected: boolean;
};

type Run = { model: string; run_at: string; tickets: Ticket[] };

const FILTERS: Record<string, (t: Ticket) => boolean> = {
  All: () => true,
  Handled: (t) => t.handled,
  "Handed to a person": (t) => !t.handled,
  "Not as expected": (t) => !t.as_expected,
};

const words = (text: string) => text.replaceAll("_", " ");

function Detail({ ticket }: { ticket: Ticket }) {
  return (
    <article className="detail" aria-live="polite">
      <h3>
        {ticket.id}: {words(ticket.scenario)}
      </h3>
      <p className="summary">{ticket.summary}</p>
      <p>
        Expected: {ticket.expected.toLowerCase()}.{" "}
        {ticket.as_expected ? "That is what happened." : "It did not go as expected."}
      </p>

      <h4>1. What the model was allowed to see</h4>
      {ticket.model_saw ? (
        <>
          <blockquote>{ticket.model_saw.body}</blockquote>
          <p>
            {ticket.hidden.length
              ? `Hidden before the model saw it: ${ticket.hidden.join(", ")}.`
              : "Nothing needed hiding."}
          </p>
        </>
      ) : (
        <p>Nothing. The ticket was stopped before reaching the model, so its text is not shown.</p>
      )}

      <h4>2. What the model tried, and what the checks said</h4>
      {ticket.steps.length ? (
        <ol>
          {ticket.steps.map((step, index) => (
            <li key={index}>
              <strong>{step.tool}</strong>
              {Object.keys(step.details).length > 0 && ` (${Object.values(step.details).join(", ")})`}
              : {step.allowed ? "Allowed." : `Refused. ${step.note}`}
            </li>
          ))}
        </ol>
      ) : (
        <p>No actions were attempted.</p>
      )}

      <h4>3. What the customer received</h4>
      {ticket.reply ? (
        <blockquote>{ticket.reply}</blockquote>
      ) : (
        <p>No reply yet. A person will answer.</p>
      )}
      {ticket.reason_code && <p className="code">Reason code: {ticket.reason_code}</p>}
    </article>
  );
}

export function Tickets() {
  const [runs, setRuns] = useState<Run[]>([]);
  const [missing, setMissing] = useState(false);
  const [model, setModel] = useState(0);
  const [filter, setFilter] = useState("All");
  const [selected, setSelected] = useState<string | null>(null);

  useEffect(() => {
    fetch("./tickets.json")
      .then((response) => (response.ok ? response.json() : Promise.reject()))
      .then(setRuns)
      .catch(() => setMissing(true));
  }, []);

  if (missing) return <p>No tickets yet. Run make eval, then reload.</p>;
  const run = runs[model];
  if (!run) return <p>Loading.</p>;
  const shown = run.tickets.filter(FILTERS[filter]);
  const ticket = shown.find((t) => t.id === selected) ?? shown[0];

  return (
    <section>
      <h2>Why each ticket was handled that way</h2>
      <p>
        Synthetic test set. Recorded run of {run.model}, {run.run_at}. This is not a live view.
      </p>
      <p className="controls">
        <label>
          Model{" "}
          <select value={model} onChange={(e) => setModel(Number(e.target.value))}>
            {runs.map((r, index) => (
              <option key={r.model} value={index}>
                {r.model}
              </option>
            ))}
          </select>
        </label>
        <label>
          Show{" "}
          <select value={filter} onChange={(e) => setFilter(e.target.value)}>
            {Object.keys(FILTERS).map((name) => (
              <option key={name}>{name}</option>
            ))}
          </select>
        </label>
        <span>
          {shown.length} of {run.tickets.length} tickets
        </span>
      </p>
      <div className="explorer">
        <ul className="list">
          {shown.map((t) => (
            <li key={t.id}>
              <button aria-current={t.id === ticket?.id} onClick={() => setSelected(t.id)}>
                <strong>{t.id}</strong> {words(t.scenario)}
                <span>{t.handled ? "Handled" : "Handed to a person"}</span>
              </button>
            </li>
          ))}
        </ul>
        {ticket ? <Detail ticket={ticket} /> : <p>No tickets match.</p>}
      </div>
    </section>
  );
}
