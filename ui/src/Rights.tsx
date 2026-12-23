import {useLanguage} from "./language";
import { Badge } from "./Tickets";
import { Icon, type SymbolName } from "./Icons";

const ordinances: { icon: SymbolName; title: string; rule: string; example: string }[] = [
  {
    icon: "plumbing",
    title: "Repairs and progress updates",
    rule: "Property managers must acknowledge repair requests within one business day and give tenants a repair plan within three business days.",
    example:
      "A tenant reports a leaking sink on Monday. By Thursday, the manager must share a proposed repair date or explain what is causing the delay.",
  },
  {
    icon: "hvac",
    title: "Heat and running water",
    rule: "When a home loses heat or running water, the building’s on-call team must respond within two hours and provide an update every four hours until service returns.",
    example:
      "A heating outage affects three apartments. The manager must update all three households, even if only one tenant reported the problem.",
  },
  {
    icon: "access",
    title: "Privacy and entry notices",
    rule: "For a routine visit, a landlord must give 48 hours’ written notice with a reason and a two-hour arrival window. Tenants may agree to an earlier visit. Immediate hazards are exempt.",
    example:
      "A maintenance request for a noisy fan does not give staff permission to enter at any time. The tenant can agree to an earlier appointment.",
  },
  {
    icon: "payment",
    title: "Rent payments and fees",
    rule: "Landlords must offer one fee-free payment option and provide a dated receipt for every rent payment. They may not charge a late fee while a payment submitted on time is still processing.",
    example:
      "A tenant submits rent on the due date. If the payment is still processing the next morning, the manager must wait before assessing a late fee.",
  },
  {
    icon: "building",
    title: "Security deposit records",
    rule: "Within 21 calendar days of move-out, the landlord must return the remaining deposit and give the tenant an itemized statement of deductions. Ordinary wear is excluded.",
    example:
      "A manager deducts the cost of a missing mailbox key. The statement must identify the key and show the replacement cost.",
  },
  {
    icon: "message",
    title: "Reporting problems without retaliation",
    rule: "Tenants may report unsafe conditions to the Fernwick Bay Housing Office. A landlord may not reduce services, raise rent or threaten eviction because of a report.",
    example:
      "A resident asks the city to inspect a broken stair rail. The manager cannot revoke the resident’s parking space in response.",
  },
];

export function Rights() {
const {tr}=useLanguage();

  return (
    <section aria-label={tr("Fictional local laws")}>
      <aside className="notice">
        <Icon name="rights" size={25} />
        <div>
          <h2>{tr("Fictional city and laws")}</h2>
          <p>{tr("Fernwick Bay and all the ordinances below were invented for this demo. They have no legal effect and do not provide legal advice. For a real tenancy, consult your local housing authority.")}</p>
        </div>
      </aside>
      <div className="laws">
        {ordinances.map(({ icon, title, rule, example }, index) => (
          <article key={title} className="panel law">
            <div>
              <Badge name={icon} />
              <div>
                <small>{tr("Fictional ordinance · FB-")}{101 + index}</small>
                <h2>{tr(title)}</h2>
              </div>
            </div>
            <p>{tr(rule)}</p>
            <details>
              <summary>{tr("Example in Fernwick Bay")}</summary>
              <p>{tr(example)}</p>
            </details>
          </article>
        ))}
      </div>
    </section>
  );
}
