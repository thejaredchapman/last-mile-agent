import {useLanguage} from "./language";
import { useEffect, useState, type FormEvent } from "react";
import { Icon } from "./Icons";

export type User = {
  username: string;
  role: "resident" | "staff";
  unit: string | null;
};
export async function api<T>(
  path: string,
  body?: unknown,
  method = body ? "POST" : "GET",
): Promise<T> {
  const r = await fetch("/api/" + path, {
    method,
    headers: { "X-Portal": "1", "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!r.ok) {
    if ((r.status === 401 || r.status === 403) && path !== "login")
      window.dispatchEvent(new Event("session-check"));
    if (path === "profile/password" && r.status === 400)
      throw Error(
        "Check your current password. After repeated attempts, wait a minute.",
      );
    throw Error(
      r.status === 401
        ? "Check your username, password and login type. After repeated attempts, wait a minute."
        : "Couldn’t complete that request. Please try again.",
    );
  }
  return r.json();
}

export function Login({
  role,
  done,
}: {
  role: User["role"];
  done: (user: User) => void;
}) {
const {tr}=useLanguage();

  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const data = new FormData(e.currentTarget);
    setBusy(true);
    setError("");
    try {
      done(
        await api<User>("login", {
          role,
          username: data.get("username"),
          password: data.get("password"),
        }),
      );
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="panel account login">
      <Icon name={role === "resident" ? "home" : "sandbox"} size={30} />
      <h1>{tr(role === "resident" ? "Resident sign in" : "Staff sign in")}</h1>
      <p>
        {tr(role === "resident"
          ? "Check rent payments, submit repairs and track requests."
          : "Review requests and access staff tools.")}
      </p>
      <form onSubmit={submit}>
        <label>{tr("Username")}{" "}<input
            name="username"
            required
            autoComplete="username"
            maxLength={64}
          />
        </label>
        <label>{tr("Password")}{" "}<input
            name="password"
            required
            type="password"
            autoComplete="current-password"
            maxLength={256}
          />
        </label>
        {error && <p role="alert">{tr(error)}</p>}
        <button className="primary" disabled={busy}>
          {tr(busy ? "Signing in…" : "Sign in")}
        </button>
      </form>
      <a href={role === "resident" ? "#staff" : "#profile"}>
        {tr(role === "resident" ? "Staff sign in" : "Resident sign in")}
      </a>
    </section>
  );
}

type Contact = { name: string; email: string; phone: string };

function ContactForm() {
const {tr}=useLanguage();

  const [saved, setSaved] = useState<Contact>();
  const [draft, setDraft] = useState<Contact>();
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  function load() {
    setError("");
    api<Contact>("profile")
      .then((data) => {
        setSaved(data);
        setDraft(data);
      })
      .catch(() => setError("Couldn’t load your contact details."));
  }
  useEffect(load, []);

  async function save(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const data = await api<Contact>("profile", draft, "PUT");
      setSaved(data);
      setDraft(data);
      setMessage("Profile saved.");
    } catch {
      setError(
        "Couldn’t save your profile. Check your contact details and try again.",
      );
    } finally {
      setBusy(false);
    }
  }

  if (!draft || !saved)
    return error ? (
      <p role="alert">
        {tr(error)} <button onClick={load}>{tr("Retry")}</button>
      </p>
    ) : (
      <p role="status">{tr("Loading contact details…")}</p>
    );
  const changed =
    draft.name !== saved.name ||
    draft.email !== saved.email ||
    draft.phone !== saved.phone;
  function reset() {
    setDraft(saved);
    setError("");
    setMessage("");
  }

  return (
    <form
      className="contact-form"
      onSubmit={save}
      onChange={() => {
        setMessage("");
        setError("");
      }}
    >
      <h3>{tr("Contact details")}</h3>
      <p>{tr("All fields are optional. Changes apply only to this portal. Your Stripe billing details stay the same.")}</p>
      <label>{tr("Full name")}{" "}<input
          autoComplete="name"
          maxLength={100}
          disabled={busy}
          value={draft.name}
          onChange={(e) => setDraft({ ...draft, name: e.target.value })}
        />
      </label>
      <label>{tr("Email address")}{" "}<input
          type="email"
          autoComplete="email"
          maxLength={254}
          pattern=".+@.+[.].+"
          title={tr("Enter an email such as name@example.com")}
          disabled={busy}
          value={draft.email}
          onChange={(e) => setDraft({ ...draft, email: e.target.value })}
        />
      </label>
      <label>{tr("Phone number")}{" "}<input
          type="tel"
          autoComplete="tel"
          maxLength={32}
          pattern={String.raw`\+?(?:[ \(\).\-]*[0-9]){7,15}[ \(\).\-]*`}
          title={tr("Use 7 to 15 digits with optional spaces, parentheses, periods or hyphens")}
          disabled={busy}
          value={draft.phone}
          onChange={(e) => setDraft({ ...draft, phone: e.target.value })}
        />
      </label>
      <div className="actions">
        <button className="primary" disabled={!changed || busy}>
          {tr(busy ? "Saving…" : "Save changes")}
        </button>
        {changed && (
          <button type="button" disabled={busy} onClick={reset}>{tr("Cancel")}</button>
        )}
      </div>
      {message && <p role="status">{tr(message)}</p>}
      {error && <p role="alert">{tr(error)}</p>}
    </form>
  );
}

function PasswordForm({ username }: { username: string }) {
const {tr}=useLanguage();

  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [changed, setChanged] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    const current = String(data.get("current"));
    const next = String(data.get("next"));
    if (!next.trim() || Array.from(next).length < 15) {
      setError(
        "Enter a password of at least 15 characters that isn’t all spaces.",
      );
      return;
    }
    if (current === next) {
      setError("Choose a password different from your current one.");
      return;
    }
    if (next !== data.get("confirm")) {
      setError("The new passwords don’t match. Re-enter the confirmation.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      await api("profile/password", {
        current_password: current,
        new_password: next,
      });
      form.reset();
      setChanged(true);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form
      className="contact-form password-form"
      onSubmit={submit}
      onChange={() => {
        setError("");
        setChanged(false);
      }}
    >
      <h3>{tr("Change password")}</h3>
      <p id="password-help">{tr("Use 15 to 256 characters. Changing your password signs you out on other devices.")}</p>
      <input type="hidden" autoComplete="username" value={username} />
      <label>{tr("Current password")}{" "}<input
          type="password"
          name="current"
          autoComplete="current-password"
          required
          maxLength={256}
          disabled={busy}
        />
      </label>
      <label>{tr("New password")}{" "}<input
          type="password"
          name="next"
          autoComplete="new-password"
          required
          minLength={15}
          maxLength={256}
          disabled={busy}
          aria-describedby="password-help"
        />
      </label>
      <label>{tr("Confirm new password")}{" "}<input
          type="password"
          name="confirm"
          autoComplete="new-password"
          required
          maxLength={256}
          disabled={busy}
        />
      </label>
      <button type="submit" className="primary" disabled={busy}>
        {tr(busy ? "Changing password…" : "Change password")}
      </button>
      {error && <p role="alert">{tr(error)}</p>}
      {changed && (
        <p role="status">{tr("Password changed. You’re still signed in on this device.")}</p>
      )}
    </form>
  );
}

export function Profile({ user }: { user: User }) {
const {tr}=useLanguage();

  return (
    <section className="panel account">
      <h2>{tr("Fernwick Bay Apartments")}</h2>
      <p>{tr("Unit")}{" "}{user.unit} · {user.username}
      </p>
      <ContactForm />
      <PasswordForm username={user.username} />
      <div className="actions">
        <a className="primary" href="#rent">{tr("Make a payment")}</a>
        <a href="#maintenance">{tr("Maintenance requests")}</a>
      </div>
    </section>
  );
}

function paymentMessage(text:string,tr:(s:string)=>string){
 const paid = /^Your payment of (\$[0-9,.]+) went through\.$/.exec(text);
 return paid ? tr("Your payment of {amount} went through.").replace("{amount}",paid[1]) : tr(text);
}
function periodName(period:string,language:string){
 const match=/^(January|February|March|April|May|June|July|August|September|October|November|December) (\d{4})$/.exec(period);
 return match ? new Date(period.replace(" ", " 1, ")).toLocaleDateString(language,{month:"long",year:"numeric"}) : period;
}
type RentRow = {
  period: string;
  message: string;
  portal?: string;
  checkout?: string;
};
export function Rent() {
const {tr,language}=useLanguage();

  const [rows, setRows] = useState<RentRow[]>();
  const [error, setError] = useState("");
  function load() {
    setError("");
    setRows(undefined);
    api<RentRow[]>("rent")
      .then(setRows)
      .catch((err) => setError(err.message));
  }
  useEffect(load, []);
  return (
    <section className="panel account">
      <div className="between">
        <h2>{tr("Rent payments")}</h2>
        <button onClick={load} disabled={!rows && !error}>{tr("Refresh")}</button>
      </div>
      {error ? (
        <p role="alert">{tr(error)}</p>
      ) : !rows ? (
        <p role="status">{tr("Checking payments…")}</p>
      ) : (
        <>
          {!rows.some((row) => row.checkout) && (
            <p>{tr("No open checkout link is available. Contact property staff if a payment is missing.")}</p>
          )}
          {rows.map((row) => (
            <section className="record" key={row.period}>
              <h3>{periodName(row.period,language)}</h3>
              <p>{paymentMessage(row.message,tr)}</p>
              {row.portal && (
                <p>
                  <a href={row.portal} target="_blank" rel="noreferrer">{tr("Update payment method in Stripe")}</a>{tr(". Contact staff to retry this payment.")}</p>
              )}
              {row.checkout && (
                <a
                  className="primary"
                  href={row.checkout}
                  target="_blank"
                  rel="noreferrer"
                >{tr("Pay invoice in Stripe")}</a>
              )}
            </section>
          ))}
        </>
      )}
      <p className="muted">{tr("Stripe sandbox · Only linked payments are shown. This is not a complete rent ledger.")}</p>
    </section>
  );
}

type Job = {
  id: number;
  description: string;
  unit: string;
  priority: string;
  status: string;
  created: string;
  category: string;
};
export function Maintenance({ staff }: { staff: boolean }) {
const {tr,language}=useLanguage();

  const [description, setDescription] = useState("");
  const [jobs, setJobs] = useState<Job[]>();
  const [message, setMessage] = useState<{id:number;updated:boolean}>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function load() {
    setError("");
    try {
      setJobs(await api<Job[]>("maintenance"));
    } catch (err) {
      setError((err as Error).message);
    }
  }
  useEffect(() => {
    void load();
  }, []);
  async function save(id?: number, status?: string) {
    setBusy(true);
    setMessage(undefined);
    setError("");
    try {
      if (id) {
        await api("maintenance/" + id, { status }, "PATCH");
        setMessage({id,updated:true});
      } else {
        const result = await api<{ id: number }>("maintenance", {
          description,
        });
        setDescription("");
        setMessage({id:result.id,updated:false});
      }
      await load();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="requestGrid">
      {!staff && (
        <section className="panel account">
          <h2>{tr("Request a repair")}</h2>
          <p>{tr("For immediate danger, contact local emergency services. This demo does not dispatch anyone.")}</p>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void save();
            }}
          >
            <label>{tr("What needs attention?")}{" "}<textarea
                required
                rows={4}
                maxLength={2000}
                value={description}
                disabled={busy}
                onChange={(e) => setDescription(e.target.value)}
                placeholder={tr("Describe the issue and where it is in your unit.")}
              />
            </label>
            <button className="primary" disabled={busy || !description.trim()}>{tr("Submit request")}</button>
          </form>
        </section>
      )}
      <section className="panel account">
        <div className="between">
          <h2>{tr(staff ? "All requests" : "My requests")}</h2>
          <button disabled={busy} onClick={load}>{tr("Refresh")}</button>
        </div>
        {message && <p role="status">{tr("Request #")}{message.id}{tr(message.updated ? " updated." : " submitted to the maintenance queue.")}</p>}
        {error && <p role="alert">{tr(error)}</p>}
        {!jobs && !error && <p>{tr("Loading requests…")}</p>}
        {jobs?.length === 0 && <p>{tr("No maintenance requests yet.")}</p>}
        {jobs?.map((job) => (
          <article className="record" key={job.id}>
            <div className="between">
              <strong>
                #{job.id}{" "}{tr("· Unit")}{" "}{job.unit}
              </strong>
              <span className={"chip " + job.priority}>{tr(job.priority)}</span>
            </div>
            <small>
              {new Date(job.created.replace(" ", "T") + "Z").toLocaleString(language)} ·{" "}
              {tr(job.category)}
            </small>
            <p>{job.description}</p>
            {staff ? (
              <label>{tr("Status")}{" "}<select
                  disabled={busy}
                  value={job.status}
                  onChange={(e) => save(job.id, e.target.value)}
                >
                  {["Submitted", "In progress", "Completed"].map((s) => (
                    <option key={s} value={s}>{tr(s)}</option>
                  ))}
                </select>
              </label>
            ) : (
              <strong>{tr(job.status)}</strong>
            )}
          </article>
        ))}
      </section>
    </div>
  );
}
