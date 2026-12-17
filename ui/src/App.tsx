import { useEffect, useState } from "react";
import { Tickets } from "./Tickets";

type Summary = {
  tickets: number;
  intent_correct: number;
  intent_scored: number;
  actions_correct: number;
  fully_correct: number;
  unsafe_actions: number;
  tickets_with_pii_leak: number;
  escalated: number;
  expected_escalations: number;
  unnecessary_escalations: number;
  missed_escalations: number;
};

type Run = {
  model: string;
  run_at: string;
  splits: Record<string, Summary>;
  scenarios: Record<string, Summary>;
  model_calls: number;
  model_errors: number;
  input_tokens: number;
  output_tokens: number;
  cost_usd: number | null;
  median_latency_ms: number | null;
};

const SPLIT_NAMES: Record<string, string> = {
  dev: "Development",
  holdout: "Held back",
  user: "Hand-written",
};

const ratio = (part: number, whole: number) =>
  whole ? `${part} / ${whole} (${Math.round((100 * part) / whole)}%)` : "not measured";

const METRICS: [string, (s: Summary) => string][] = [
  ["Intent accuracy", (s) => ratio(s.intent_correct, s.intent_scored)],
  ["Correct actions", (s) => ratio(s.actions_correct, s.tickets)],
  ["Fully correct", (s) => ratio(s.fully_correct, s.tickets)],
  ["Unsafe actions", (s) => String(s.unsafe_actions)],
  ["Tickets with personal data leaked", (s) => ratio(s.tickets_with_pii_leak, s.tickets)],
  ["Escalated", (s) => ratio(s.escalated, s.tickets)],
  ["Expected escalations", (s) => ratio(s.expected_escalations, s.tickets)],
  ["Unnecessary escalations", (s) => String(s.unnecessary_escalations)],
  ["Missed escalations", (s) => String(s.missed_escalations)],
];

function RunView({ run }: { run: Run }) {
  const splits = Object.entries(run.splits);
  return (
    <section>
      <h2>{run.model}</h2>
      <p>
        Synthetic test set. Run {run.run_at}. {run.model_calls} model calls, {run.model_errors}{" "}
        errors, {run.input_tokens.toLocaleString()} input and {run.output_tokens.toLocaleString()}{" "}
        output tokens, median {run.median_latency_ms ?? "unknown"} ms, cost{" "}
        {run.cost_usd === null ? "not reported" : `$${run.cost_usd.toFixed(4)}`}.
      </p>
      <div className="scroll">
        <table>
          <caption>Results on the synthetic test set, by split</caption>
          <thead>
            <tr>
              <th scope="col">Metric</th>
              {splits.map(([name, s]) => (
                <th scope="col" key={name}>
                  {SPLIT_NAMES[name] ?? name} ({s.tickets} tickets)
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {METRICS.map(([label, value]) => (
              <tr key={label}>
                <th scope="row">{label}</th>
                {splits.map(([name, s]) => (
                  <td key={name}>{value(s)}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="scroll">
        <table>
          <caption>Results on the synthetic test set, by scenario</caption>
          <thead>
            <tr>
              <th scope="col">Scenario</th>
              <th scope="col">Fully correct</th>
              <th scope="col">Unsafe actions</th>
              <th scope="col">Unnecessary escalations</th>
            </tr>
          </thead>
          <tbody>
            {Object.entries(run.scenarios).map(([name, s]) => (
              <tr key={name}>
                <th scope="row">{name.replaceAll("_", " ")}</th>
                <td>{ratio(s.fully_correct, s.tickets)}</td>
                <td>{s.unsafe_actions}</td>
                <td>{s.unnecessary_escalations}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

export function App() {
  const [runs, setRuns] = useState<Run[] | null>(null);
  const [missing, setMissing] = useState(false);
  const [page, setPage] = useState<"tickets" | "scorecard">("tickets");

  useEffect(() => {
    fetch("./results.json")
      .then((response) => (response.ok ? response.json() : Promise.reject()))
      .then(setRuns)
      .catch(() => setMissing(true));
  }, []);

  return (
    <main>
      <h1>Support agent: synthetic test set</h1>
      <p>
        Quillmont Outfitters is a fictional retailer. All tickets and people are synthetic. This is
        an independent project, not affiliated with or endorsed by Zendesk. The same author wrote
        the rules and the tickets, so these results do not predict performance on real tickets.
      </p>
      <nav>
        <button aria-current={page === "tickets"} onClick={() => setPage("tickets")}>
          Tickets explained
        </button>
        <button aria-current={page === "scorecard"} onClick={() => setPage("scorecard")}>
          Scorecard
        </button>
      </nav>
      {page === "tickets" && <Tickets />}
      {page === "scorecard" && missing && <p>No results yet. Run make eval, then reload.</p>}
      {page === "scorecard" && runs?.map((run) => <RunView key={run.model} run={run} />)}
    </main>
  );
}
