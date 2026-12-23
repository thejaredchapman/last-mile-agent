import {useLanguage,LanguagePicker} from "./language";
import { useEffect, useRef, useState } from "react";
import { Login, Rent, Profile, Maintenance, api, type User } from "./Account";
import { Welcome, Utilities } from "./Residents";
import { Rights } from "./Rights";
import { Apartments } from "./Apartments";
import { Tickets, Scorecard, type Ticket } from "./Tickets";
import { Icon, Neighborhood } from "./Icons";

const pages = {
  home: ["Home", ""],
  rent: ["Make a payment", "Review your linked payments and any open Stripe sandbox invoice."],
  maintenance: ["Maintenance", ""],
  profile: ["My profile", "Your resident account"],
  staff: ["Staff sign in", ""],
  utilities: [
    "Utilities",
    "Find service setup and issue reporting contacts in fictional Fernwick Bay.",
  ],
  tickets: [
    "Tickets explained",
    "Explore how maintenance requests and Stripe payments are handled.",
  ],
  scorecard: ["Scorecard", "See how the support rules performed on simulated resident requests."],
  rights: [
    "Tenant rights",
    "A guide to local housing rules in the imaginary city of Fernwick Bay.",
  ],
  apartments: [
    "Apartment support",
    "Prepare a resident reply with maintenance guidance or a Stripe sandbox lookup.",
  ],
};
type Page = keyof typeof pages;
const keys = Object.keys(pages) as Page[];
function currentPage() {
  return keys.find((k) => location.hash === "#" + k) ?? "home";
}

export function App() {
const {tr,language}=useLanguage();

  const [page, setPage] = useState(currentPage);
  const [user, setUser] = useState<User | null>();
  const [failed, setFailed] = useState(false);
  const [today, setToday] = useState(new Date());
  const staffPages: Page[] = ["tickets", "scorecard", "apartments", "staff"];
  const privateResident: Page[] = ["profile", "rent"];
  const isStaff = user?.role === "staff";
  const staffPage = staffPages.includes(page);
  const restricted = staffPage || privateResident.includes(page) || page === "maintenance";
  const showLogin = restricted && !user;
  const denied = (staffPage && !isStaff) || (privateResident.includes(page) && isStaff);
  const home = isStaff ? "tickets" : "home";
  const links: Page[] = isStaff
    ? ["tickets", "scorecard", "apartments", "maintenance"]
    : user
      ? ["home", "rent", "maintenance", "profile"]
      : ["home", "utilities", "rights", "profile", "staff"];
  function signedIn(account: User) {
    setUser(account);
    setMenu(false);
    location.hash =
      account.role === "staff"
        ? staffPage && page !== "staff"
          ? page
          : "tickets"
        : staffPage
          ? "profile"
          : page;
    localStorage.setItem("session-change", String(Date.now()));
  }
  async function signOut() {
    try {
      await api("logout", {});
      localStorage.setItem("session-change", String(Date.now()));
      location.hash = "home";
      location.reload();
    } catch {
      setFailed(true);
    }
  }
  useEffect(() => {
    let active = true;
    async function refresh() {
      try {
        const account = await api<User | null>("session");
        if (active) {
          setUser((prev) => {
            if (prev !== undefined && prev?.username !== account?.username) {
              location.reload();
              return undefined;
            }
            return account;
          });
          setFailed(false);
        }
      } catch {
        if (active) setFailed(true);
      }
    }
    function changed(e: StorageEvent) {
      if (e.key === "session-change") location.reload();
    }
    void refresh();
    const timer = window.setInterval(() => {
      setToday(new Date());
      void refresh();
    }, 60000);
    window.addEventListener("focus", refresh);
    window.addEventListener("session-check", refresh);
    window.addEventListener("storage", changed);
    return () => {
      active = false;
      clearInterval(timer);
      window.removeEventListener("focus", refresh);
      window.removeEventListener("storage", changed);
      window.removeEventListener("session-check", refresh);
    };
  }, []);
  const [menu, setMenu] = useState(false);
  const [examples, setExamples] = useState<Ticket[]>([]);
  const [error, setError] = useState(false);
  const toggle = useRef<HTMLButtonElement>(null);
  const [filter, setFilter] = useState("All");
  const [selected, select] = useState("");
  const [search, setSearch] = useState("");

  function load() {
    setError(false);
    fetch("/api/examples")
      .then((r) => {
        if (!r.ok) throw Error();
        return r.json();
      })
      .then(setExamples)
      .catch(() => setError(true));
  }

  useEffect(() => {
    const navigate = () => {
      setPage(currentPage());
      setMenu(false);
      window.scrollTo(0, 0);
    };
    const escape = (e: KeyboardEvent) => {
      if (e.key === "Escape" && toggle.current?.getAttribute("aria-expanded") === "true") {
        setMenu(false);
        toggle.current.focus();
      }
    };
    window.addEventListener("hashchange", navigate);
    window.addEventListener("keydown", escape);
    return () => {
      window.removeEventListener("hashchange", navigate);
      window.removeEventListener("keydown", escape);
    };
  }, []);
  useEffect(() => {
    if (isStaff && ["tickets", "scorecard"].includes(page) && !examples.length && !error) load();
    document.title = tr(pages[page][0]) + " · Last Mile";
  }, [page, isStaff,language]);

  return (
    <>
      <header>
        <div className="wrap bar">
          <a className="brand" href={"#" + home} onClick={() => setMenu(false)}>
            <svg width="36" height="36" viewBox="0 0 36 36" fill="#c7f584" aria-hidden="true">
              <path d="M2 32V13L17 3v29h-5V12l-5 4v16zM20 32V6l14 9v17h-5V18l-4-3v17z" />
            </svg>
            Last Mile
          </a>
          <button
            ref={toggle}
            className="hamburger"
            aria-label={tr(menu ? "Close menu" : "Open menu")}
            aria-expanded={menu}
            aria-controls="main-nav"
            onClick={() => setMenu(!menu)}
          >
            <Icon name={menu ? "close" : "menu"} size={25} />
          </button>
          <nav id="main-nav" className={menu ? "open" : ""} aria-label={tr("Main")}>
            {links.map((k) => (
              <a
                key={k}
                href={"#" + k}
                aria-current={page === k ? "page" : undefined}
                onClick={() => setMenu(false)}
              >
                <Icon name={k} />
                {tr(!user && k === "profile" ? "Resident sign in" : pages[k][0])}
              </a>
            ))}
            {user && (
              <button className="signout" onClick={signOut}>{tr("Sign out")}</button>
            )}
          </nav>
        </div>
      </header>
      <main className="wrap" onClick={() => setMenu(false)}>
        <div className="dateline">
          <span>
            {user
              ? isStaff
                ? tr("Staff")+" · " + user.username
                : tr("Resident")+" · "+tr("Unit")+" " + user.unit
              : "Fernwick Bay"}
          </span>
          <LanguagePicker/><time>
            {today.toLocaleDateString(language, {
              weekday: "long",
              year: "numeric",
              month: "short",
              day: "numeric",
            })}
          </time>
        </div>
        {failed ? (
          <p role="alert">{tr("Connection lost. Reload the app and sign in again.")}</p>
        ) : user === undefined ? (
          <p>{tr("Loading…")}</p>
        ) : showLogin ? (
          <Login key={page} role={staffPage ? "staff" : "resident"} done={signedIn} />
        ) : denied ? (
          <section className="panel account">
            <h1>{tr("Access restricted")}</h1>
            <p>{tr("Sign out to switch accounts.")}</p>
            <a href={"#" + home}>{tr("Return home")}</a>
          </section>
        ) : (
          <>
            {page !== "home" && (
              <div className="hero">
                <div>
                  <h1>{tr(pages[page][0])}</h1>
                  <p>
                    {tr(page === "maintenance"
                      ? isStaff
                        ? "Review and update requests from residents."
                        : "Submit repairs and follow their progress."
                      : pages[page][1])}
                  </p>
                </div>
                <Neighborhood />
              </div>
            )}
            {page === "profile" && user ? (
              <Profile user={user} />
            ) : page === "rent" ? (
              <Rent />
            ) : page === "maintenance" ? (
              <Maintenance staff={isStaff} />
            ) : page === "staff" ? (
              <a href="#tickets">{tr("Open staff tools")}</a>
            ) : page === "home" ? (
              <Welcome today={today} role={user?.role} />
            ) : page === "utilities" ? (
              <Utilities />
            ) : page === "rights" ? (
              <Rights />
            ) : page === "apartments" ? (
              <Apartments />
            ) : error ? (
              <p role="alert">{tr("Couldn’t load the examples.")}{" "}<button onClick={load}>{tr("Try again")}</button>
              </p>
            ) : !examples.length ? (
              <p role="status">{tr("Loading examples…")}</p>
            ) : page === "scorecard" ? (
              <Scorecard
                rows={examples}
                open={(id) => {
                  select(id);
                  setSearch("");
                  setFilter("All");
                  location.hash = "tickets";
                }}
              />
            ) : (
              <Tickets
                {...{ rows: examples, filter, setFilter, selected, select, search, setSearch }}
              />
            )}
          </>
        )}
        <footer>
          <span>{tr("Last Mile · Fernwick Bay demo")}</span>
          <span>{tr("Made by")}{" "}
            <a href="https://www.linkedin.com/in/thejaredchapman" target="_blank" rel="noreferrer">
              Jared Chapman · LinkedIn
            </a>
          </span>
        </footer>
      </main>
    </>
  );
}
