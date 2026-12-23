import {useLanguage} from "./language";
import type { User } from "./Account";
import { Weather } from "./Weather";
import { useState } from "react";
import { Icon, Neighborhood, type SymbolName } from "./Icons";
import { Badge } from "./Tickets";

export function Welcome({ today, role }: { today: Date; role?: User["role"] }) {
const {tr}=useLanguage();

  return (
    <div className="welcome">
      <section className="greeting">
        <div className="eyebrow">
          <Icon name="home" size={16} />{tr("Fernwick Bay Apartments")}</div>
        <h1>{tr("Welcome home!")}</h1>
        <p>{tr("Thank you for making Fernwick Bay your home. We’re glad you’re part of our community.")}</p>
        {!role && (
          <div className="signin-prompt">
            <p>{tr("Please sign in to make a payment, maintenance request or make changes to your profile.")}</p>
            <button
              type="button"
              className="primary"
              onClick={() => {
                window.location.hash = "profile";
              }}
            >{tr("Sign in")}</button>
          </div>
        )}
        {role === "resident" && (
          <div className="actions">
            <a className="primary" href="#rent">
              <Icon name="payment" />{tr("Make a payment")}</a>
            <a href="#profile">
              <Icon name="profile" />{tr("My profile")}</a>
            <a href="#maintenance">
              <Icon name="tool" />{tr("Maintenance")}</a>
          </div>
        )}
        <Neighborhood />
      </section>
      <Weather today={today} />
      <div className="resources">
        <a className="panel" href="#utilities">
          <Badge name="electrical" />
          <div>
            <h2>{tr("Utilities")}</h2>
            <p>{tr("Set up service or find a contact for an issue.")}</p>
          </div>
          <Icon name="right" />
        </a>
        <a className="panel" href="#rights">
          <Badge name="rights" />
          <div>
            <h2>{tr("Tenant rights")}</h2>
            <p>{tr("Explore local rules for repairs, rent and privacy.")}</p>
          </div>
          <Icon name="right" />
        </a>
      </div>
      <p className="demo-note">{tr("Fernwick Bay is fictional. Its local laws and utility contacts are examples for this demo.")}</p>
    </div>
  );
}

const utilities: {
  icon: SymbolName;
  service: string;
  name: string;
  slug: string;
  start: string;
  issue: string;
}[] = [
  {
    icon: "electrical",
    service: "Electricity",
    name: "Baylight Electric",
    slug: "baylight",
    start:
      "Start or transfer electricity with your unit number and move-in date.",
    issue:
      "For an outage, note when it started and whether shared spaces also lost power.",
  },
  {
    icon: "plumbing",
    service: "Water & sewer",
    name: "Fernwick Water Works",
    slug: "water",
    start:
      "Check whether water is included in your lease before opening a separate account.",
    issue:
      "Report low pressure or a service interruption. For a leaking fixture, contact building maintenance.",
  },
  {
    icon: "flame",
    service: "Natural gas",
    name: "Juniper Cove Gas",
    slug: "juniper",
    start: "Request a meter reading and arrange a service start date.",
    issue:
      "For routine meter or billing issues, have the billing period and unit number ready.",
  },
  {
    icon: "wifi",
    service: "Internet",
    name: "Tidepine Fiber",
    slug: "tidepine",
    start: "Check coverage for your unit and choose an installation date.",
    issue:
      "Report connection problems with the time service stopped and which devices are affected.",
  },
  {
    icon: "bin",
    service: "Trash & recycling",
    name: "Fernwick Bay Sanitation",
    slug: "bins",
    start: "Ask for the building’s pickup calendar and recycling instructions.",
    issue:
      "Report a missed pickup or damaged bin with its location and collection day.",
  },
  {
    icon: "hvac",
    service: "District heating",
    name: "Fernwick Thermal Co-op",
    slug: "thermal",
    start:
      "Ask if your building uses district heating and confirm the account start date.",
    issue:
      "For heating service issues, note when the heat stopped and which rooms are affected.",
  },
];

export function Utilities() {
const {tr}=useLanguage();

  const [report, setReport] = useState(false);
  return (
    <>
      <aside className="notice">
        <Icon name="utilities" size={24} />
        <div>
          <h2>{tr("Fictional utility directory")}</h2>
          <p>{tr("These providers, phone numbers and email addresses are invented for Fernwick Bay. They cannot receive requests. For real outages or emergencies, use your actual provider or local emergency services.")}</p>
        </div>
      </aside>
      <div
        className="segments purpose"
        role="group"
        aria-label={tr("Utility contacts")}
      >
        <button aria-pressed={!report} onClick={() => setReport(false)}>{tr("Set up service")}</button>
        <button aria-pressed={report} onClick={() => setReport(true)}>{tr("Report an issue")}</button>
      </div>
      <div className="laws" aria-live="polite">
        {utilities.map((u, index) => (
          <article className="panel law utility" key={u.slug}>
            <div>
              <Badge name={u.icon} />
              <div>
                <small>{u.name}{" "}{tr("· Fictional")}</small>
                <h2>{tr(u.service)}</h2>
              </div>
            </div>
            <p>{tr(report ? u.issue : u.start)}</p>
            <div className="contacts">
              <strong>{tr(report ? "Issue reporting" : "Service setup")}</strong>
              <span>
                <Icon name="phone" size={16} />
                (313) 555-01{index}
                {report ? 2 : 1}
              </span>
              <span>
                <Icon name="mail" size={16} />
                {u.slug}.{report ? "support" : "start"}@example.org
              </span>
            </div>
          </article>
        ))}
      </div>
    </>
  );
}
