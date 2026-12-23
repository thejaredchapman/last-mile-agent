import {useLanguage} from "./language";
import { useEffect, useRef, useState } from "react";
import { Icon, type SymbolName } from "./Icons";

export type Ticket = {
  id: string;
  title: string;
  unit: string;
  request: string;
  category: SymbolName;
  reason: string;
  priority: string;
  payment: string;
  reply: string;
  checks: Record<string, boolean>;
  portal: boolean;
};
const category = (t: Ticket) =>
  t.payment
    ? "Stripe payment"
    : t.category === "hvac"
      ? "Heating"
      : t.category[0].toUpperCase() + t.category.slice(1);
const passed = (t: Ticket) => Object.values(t.checks).every(Boolean);
const status: Record<string, string> = {
  succeeded: "Succeeded",
  processing: "Processing",
  requires_payment_method: "Payment method required",
  requires_action: "Verification needed",
  unlinked: "No linked payment",
  canceled: "Canceled",
};

export function Badge({ name }: { name: SymbolName }) {
  return (
    <span className={"badge " + name}>
      <Icon name={name} size={22} />
    </span>
  );
}

function Detail({ ticket: t, back }: { ticket: Ticket; back: () => void }) {
const {tr}=useLanguage();

  const [copied, setCopied] = useState("");
  const reply = t.reply.replace(
    "Update your payment method in Stripe: [customer portal link]",
    "Update your payment method in the Stripe customer portal.",
  );
  return (
    <article className="panel detail" aria-live="polite">
      <button className="back" onClick={back}>
        <Icon name="left" />{tr("All tickets")}</button>
      <div className="between">
        <span className="meta">
          {t.id} <i />{tr("Unit")}{" "}{t.unit}
        </span>
        <span className={"chip " + t.priority}>{tr(t.priority)}{" "}{tr("priority")}</span>
      </div>
      <h2>{t.title}</h2>
      <div className="tags">
        <span>
          <Icon name={t.payment ? "payment" : "tool"} size={16} />
          {tr(t.payment ? "Stripe" : "Maintenance")}
        </span>
        <i />
        {tr(t.payment ? status[t.payment] : category(t))}
      </div>
      <section className="step">
        <h3>
          <Icon name="message" />{tr("Resident request")}</h3>
        <p>{t.request}</p>
      </section>
      <section className="step">
        <h3>
          <Icon name="route" />{tr("How it was handled")}</h3>
        <p>{t.reason}</p>
        <span className={"outcome " + (passed(t) ? "ok" : "miss")}>
          <Icon name={passed(t) ? "check" : "close"} size={16} />
          {tr(passed(t) ? "All checks passed" : "Needs review")}
        </span>
      </section>
      <section className="response">
        <div className="between">
          <h3>
            <Icon name="reply" />{tr("Resident reply")}</h3>
          <button
            aria-label={tr("Copy reply")}
            title={tr("Copy reply")}
            onClick={async () => {
              try {
                await navigator.clipboard.writeText(reply);
                setCopied("Copied");
              } catch {
                setCopied("Select text to copy");
              }
            }}
          >
            <Icon name={copied === "Copied" ? "check" : "copy"} size={17} />
            {tr(copied)}
          </button>
        </div>
        <p>{reply}</p>
      </section>
      <details>
        <summary>{tr("View evaluation checks")}</summary>
        {Object.entries(t.checks).map(([name, pass]) => (
          <div className="checkline" key={name}>
            {name}
            <strong>{tr(pass ? "Passed" : "Failed")}</strong>
          </div>
        ))}
      </details>
    </article>
  );
}

type Props = {
  rows: Ticket[];
  filter: string;
  setFilter: (v: string) => void;
  search: string;
  setSearch: (v: string) => void;
  selected: string;
  select: (v: string) => void;
};
export function Tickets({ rows, filter, setFilter, search, setSearch, selected, select }: Props) {
const {tr}=useLanguage();

  const shown = rows.filter(
    (t) =>
      (filter === "All" || (filter === "Payments" ? !!t.payment : !t.payment)) &&
      [
        t.title,
        t.id,
        t.unit,
        category(t),
        t.request,
        t.priority,
        t.payment ? "stripe" : "maintenance",
      ]
        .join(" ")
        .toLowerCase()
        .includes(search.trim().toLowerCase()),
  );
  const active = shown.find((t) => t.id === selected) ?? shown[0];
  const [mobileDetail, showDetail] = useState(!!selected);
  const list = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (selected)
      list.current
        ?.querySelector<HTMLElement>("[aria-current=true]")
        ?.scrollIntoView({ block: "nearest" });
  }, [selected]);
  function mobile(show: boolean) {
    showDetail(show);
    if (matchMedia("(max-width: 900px)").matches) window.scrollTo(0, 0);
  }
  return (
    <div className={"explorer tickets " + (mobileDetail && active ? "reading" : "")}>
      <aside className="panel inbox">
        <div className="filters">
          <div className="between">
            <h2>{tr("Sample tickets")}</h2>
            <span className="count">{shown.length}</span>
          </div>
          <label className="search">
            <Icon name="search" />
            <input
              aria-label={tr("Search tickets")}
              type="search"
              placeholder={tr("Search tickets or units")}
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                select("");
              }}
            />
          </label>
          <div className="segments">
            {["All", "Maintenance", "Payments"].map((f) => (
              <button
                key={f}
                aria-pressed={filter === f}
                onClick={() => {
                  setFilter(f);
                  select("");
                  list.current?.scrollTo(0, 0);
                }}
              >
                {tr(f)}
              </button>
            ))}
          </div>
        </div>
        <div className="list" ref={list}>
          {shown.map((t) => (
            <button
              className="row"
              key={t.id}
              aria-current={active?.id === t.id}
              onClick={() => {
                select(t.id);
                mobile(true);
              }}
            >
              <Badge name={t.category} />
              <span className="rowText">
                <strong>{t.title}</strong>
                <small>{tr("Unit")}{" "}{t.unit}
                  <i />
                  {tr(category(t))}
                </small>
              </span>
              <Icon name="right" size={17} />
            </button>
          ))}
          {!shown.length && (
            <p className="empty">{tr("No matches.")}{" "}
              <button
                onClick={() => {
                  setSearch("");
                  setFilter("All");
                }}
              >{tr("Clear filters")}</button>
            </p>
          )}
        </div>
      </aside>
      {active ? (
        <Detail key={active.id} ticket={active} back={() => mobile(false)} />
      ) : (
        <p className="panel empty">{tr("Try another unit number or search term.")}</p>
      )}
    </div>
  );
}

export function Scorecard({ rows, open }: { rows: Ticket[]; open: (id: string) => void }) {
const {tr}=useLanguage();

  const [filter, setFilter] = useState("All");
  const maintenance = rows.filter((t) => !t.payment);
  const payments = rows.filter((t) => t.payment);
  const shown = filter === "Maintenance" ? maintenance : filter === "Payments" ? payments : rows;
  const passedCount = shown.filter(passed).length;
  const urgent = shown.filter((t) => t.priority === "urgent").length;
  const links = shown.filter((t) => t.portal).length;
  const percent = (n: number) => Math.round((100 * n) / shown.length);
  return (
    <section>
      <div className="between scoreHeading">
        <h2>{tr("Evaluation overview")}</h2>
        <select
          aria-label={tr("Filter scorecard")}
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
        >
          <option value="All">{tr("All tickets")}</option>
          <option value="Maintenance">{tr("Maintenance")}</option>
          <option value="Payments">{tr("Payments")}</option>
        </select>
      </div>
      <div className="stats">
        {(
          [
            ["tickets", "Sample tickets", shown.length],
            ["check", "Passed all checks", percent(passedCount) + "%"],
            ["electrical", "Urgent requests", urgent],
            ["payment", "Portal handoffs", links],
          ] as const
        ).map(([name, label, n]) => (
          <article className="panel stat" key={label}>
            <Badge name={name} />
            <strong>{n}</strong>
            <span>{tr(String(label))}</span>
          </article>
        ))}
      </div>
      <div className="charts">
        <section className="panel">
          <h2>{tr("Checks passed")}</h2>
          {Object.keys(rows[0].checks).map((name) => {
            const count = shown.filter((t) => t.checks[name]).length;
            return (
              <div className="metric" key={name}>
                <div className="between">
                  {name}
                  <strong>
                    {count} / {shown.length}
                  </strong>
                </div>
                <div className="track">
                  <span style={{ width: percent(count) + "%" }} />
                </div>
              </div>
            );
          })}
        </section>
        <section className="panel">
          <h2>{tr("Ticket mix")}</h2>
          <div className="mix">
            <div
              className="ring"
              style={{
                background:
                  "conic-gradient(#13795b " +
                  percent(shown.filter((t) => !t.payment).length) +
                  "%, #8973d1 0)",
              }}
            >
              <strong>
                {shown.length}
                <small>{tr("tickets")}</small>
              </strong>
            </div>
            <div>
              {[
                ["Maintenance", shown.filter((t) => !t.payment).length],
                ["Stripe payments", shown.filter((t) => t.payment).length],
              ].map(([label, n]) => (
                <p key={label}>
                  <i />
                  {tr(String(label))} <b>{n}</b>
                </p>
              ))}
            </div>
          </div>
          <p className="muted">{tr("Each sample runs through the apartment support rules with simulated payment data. These results cover this test set only.")}</p>
        </section>
      </div>
      <section className="panel breakdown">
        <h2>{tr("Ticket results")}</h2>
        {shown.map((t) => (
          <button key={t.id} onClick={() => open(t.id)} className="row">
            <Badge name={t.category} />
            <span className="rowText">
              <strong>{t.title}</strong>
              <small>
                {t.id}{" "}{tr("· Unit")}{" "}{t.unit}
              </small>
            </span>
            <span className={"chip " + t.priority}>{tr(t.priority)}</span>
            <span className={passed(t) ? "ok" : "miss"}>{tr(passed(t) ? "Passed" : "Review")}</span>
            <Icon name="right" />
          </button>
        ))}
      </section>
    </section>
  );
}
