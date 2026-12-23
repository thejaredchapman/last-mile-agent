"""Local accounts, server-side sessions and maintenance records."""

import hashlib
import json
import os
import secrets
import sqlite3
import time
from contextlib import closing, contextmanager
from pathlib import Path
from threading import Lock

STATE = Path(".local-state")
LIFETIME = 8 * 3600


def password_hash(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**17, r=8, p=1, maxmem=256 * 1024 * 1024)


def digest(token: str) -> bytes:
    return hashlib.sha256(token.encode()).digest()


class Portal:
    def __init__(self, directory: Path):
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.path = directory / "portal.sqlite3"
        self.path.touch(mode=0o600, exist_ok=True)
        self.login_lock = Lock()
        self.failures = {}
        with self.db() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS users (
                  username TEXT PRIMARY KEY, role TEXT NOT NULL, unit TEXT,
                  salt BLOB NOT NULL, verifier BLOB NOT NULL);
                CREATE TABLE IF NOT EXISTS profiles (
                  owner TEXT PRIMARY KEY REFERENCES users(username) ON DELETE CASCADE,
                  name TEXT NOT NULL, email TEXT NOT NULL, phone TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS payments (
                  ref TEXT PRIMARY KEY, owner TEXT NOT NULL REFERENCES users(username),
                  period TEXT NOT NULL, intent TEXT UNIQUE NOT NULL);
                CREATE TABLE IF NOT EXISTS sessions (
                  digest BLOB PRIMARY KEY, owner TEXT NOT NULL REFERENCES users(username),
                  expires INTEGER NOT NULL);
                CREATE TABLE IF NOT EXISTS requests (
                  id INTEGER PRIMARY KEY, owner TEXT NOT NULL REFERENCES users(username),
                  description TEXT NOT NULL, priority TEXT NOT NULL, category TEXT NOT NULL,
                  status TEXT DEFAULT 'Submitted', created TEXT DEFAULT CURRENT_TIMESTAMP,
                  updated TEXT DEFAULT CURRENT_TIMESTAMP);
            """)

    @contextmanager
    def db(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys = ON")
            yield db

    def add_user(self, username, password, unit=None, payments=()):
        salt = secrets.token_bytes(16)
        with self.db() as db:
            db.execute(
                "INSERT INTO users VALUES (?,?,?,?,?)",
                (
                    username,
                    "resident" if unit else "staff",
                    unit,
                    salt,
                    password_hash(password, salt),
                ),
            )
            db.executemany(
                "INSERT INTO payments VALUES (?,?,?,?)",
                [(ref, username, period, pi) for ref, period, pi in payments],
            )

    def login(self, username, password, role, previous, *, new_password=None):
        """Verify credentials and issue a new session, optionally rotating a resident password."""
        with self.login_lock, self.db() as db:
            now = int(time.time())
            row = db.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
            key = username if row else None
            recent = [t for t in self.failures.get(key, []) if t > now - 60]
            if len(recent) >= 6:
                return None
            candidate = password_hash(password, row["salt"] if row else bytes(16))
            if (
                not row
                or not secrets.compare_digest(candidate, row["verifier"])
                or row["role"] != role
            ):
                self.failures[key] = recent + [now]
                return None
            if new_password is not None:
                salt = secrets.token_bytes(16)
                verifier = password_hash(new_password, salt)
                changed = db.execute(
                    "UPDATE users SET salt=?, verifier=? WHERE username=? AND role='resident' "
                    "AND verifier=? AND EXISTS (SELECT 1 FROM sessions "
                    "WHERE owner=? AND digest=? AND expires>?)",
                    (
                        salt,
                        verifier,
                        username,
                        row["verifier"],
                        username,
                        digest(previous),
                        time.time(),
                    ),
                )
                if not changed.rowcount:
                    return None
                db.execute("DELETE FROM sessions WHERE owner=?", (username,))
            self.failures.pop(key, None)
            token = secrets.token_urlsafe(32)
            db.execute("DELETE FROM sessions WHERE expires<=? OR digest=?", (now, digest(previous)))
            db.execute(
                "INSERT INTO sessions VALUES (?,?,?)", (digest(token), username, now + LIFETIME)
            )
            return token

    def user(self, token):
        with self.db() as db:
            row = db.execute(
                "SELECT username,role,unit FROM users JOIN sessions ON owner=username "
                "WHERE digest=? AND expires>?",
                (digest(token), time.time()),
            ).fetchone()
            return dict(row) if row else None

    def logout(self, token):
        with self.db() as db:
            db.execute("DELETE FROM sessions WHERE digest=?", (digest(token),))

    def profile(self, username):
        with self.db() as db:
            row = db.execute(
                "SELECT name,email,phone FROM profiles WHERE owner=?", (username,)
            ).fetchone()
            return dict(row) if row else {"name": "", "email": "", "phone": ""}

    def save_profile(self, username, name, email, phone):
        with self.db() as db:
            db.execute(
                "INSERT INTO profiles(owner,name,email,phone) VALUES (?,?,?,?) "
                "ON CONFLICT(owner) DO UPDATE SET name=excluded.name, "
                "email=excluded.email, phone=excluded.phone",
                (username, name, email, phone),
            )

    def payments(self, username):
        with self.db() as db:
            return db.execute(
                "SELECT * FROM payments WHERE owner=? ORDER BY rowid DESC", (username,)
            ).fetchall()

    def submit(self, username, description, priority, category):
        with self.db() as db:
            return db.execute(
                "INSERT INTO requests(owner,description,priority,category) VALUES (?,?,?,?)",
                (username, description, priority, category),
            ).lastrowid

    def requests(self, user):
        sql = (
            "SELECT id,unit,description,priority,category,status,created,updated "
            "FROM requests JOIN users ON username=owner "
        )
        args = ()
        if user["role"] != "staff":
            sql += "WHERE owner=? "
            args = (user["username"],)
        with self.db() as db:
            return [dict(row) for row in db.execute(sql + "ORDER BY id DESC", args)]

    def update(self, number, status):
        with self.db() as db:
            return db.execute(
                "UPDATE requests SET status=?,updated=CURRENT_TIMESTAMP WHERE id=?",
                (status, number),
            ).rowcount


def initialize():
    store = Portal(STATE)
    with store.db() as db:
        if db.execute("SELECT 1 FROM users").fetchone():
            return
    links = json.loads(os.getenv("STRIPE_PAYMENT_MAP") or "{}")
    periods = {"apartment-204": "December 2026", "apartment-204-jan": "January 2027"}
    payments = [(ref, label, links[ref]) for ref, label in periods.items() if ref in links]
    staff, resident = secrets.token_urlsafe(18), secrets.token_urlsafe(18)
    path = STATE / "initial-logins.txt"
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
        f.write(
            f"Resident login\nUsername: resident204\nPassword: {resident}\n\n"
            f"Staff login\nUsername: staff\nPassword: {staff}\n"
        )
    store.add_user("staff", staff)
    store.add_user("resident204", resident, "204", payments)
    print(f"Initial login details saved in {path}. Move to a password manager and delete the file.")


if __name__ == "__main__":
    initialize()
