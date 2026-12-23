"""Local accounts, opaque sessions, persistent throttles and an append-only API audit trail."""
import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import time
import threading
from contextlib import contextmanager
from pathlib import Path

USERNAME = re.compile(r"[A-Za-z0-9_.-]{3,48}\Z")
ROLES = ("admin", "operator", "viewer")
HASH_GATE = threading.BoundedSemaphore(4)


def password_hash(password, salt=None):
    if not isinstance(password, str) or not 12 <= len(password) <= 256:
        raise ValueError("Password must contain 12–256 characters")
    salt = salt or secrets.token_hex(16)
    with HASH_GATE:
        key = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1, dklen=32)
    return "scrypt$" + salt + "$" + key.hex()


DUMMY_HASH = password_hash("dummy-account-password-never-used")


def verify_password(password, encoded):
    try:
        algo, salt, _ = encoded.split("$")
        return algo == "scrypt" and hmac.compare_digest(password_hash(password, salt), encoded)
    except (ValueError, TypeError):
        return False


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


class Database:
    def __init__(self, path):
        self.path = str(path)
        parent = Path(path).parent
        parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if not Path(path).exists():
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.close(fd)
        os.chmod(path, 0o600)
        with self.connect() as db:
            db.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS users(
                    id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, password TEXT NOT NULL,
                    role TEXT NOT NULL, extension TEXT NOT NULL DEFAULT '', active INTEGER NOT NULL DEFAULT 1
                );
                CREATE TABLE IF NOT EXISTS sessions(
                    token TEXT PRIMARY KEY, user_id INTEGER NOT NULL, csrf TEXT NOT NULL,
                    created REAL NOT NULL, touched REAL NOT NULL,
                    FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS limits(key TEXT PRIMARY KEY, hits INTEGER NOT NULL, until REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS audit(
                    id INTEGER PRIMARY KEY, at REAL NOT NULL, actor TEXT NOT NULL, action TEXT NOT NULL,
                    target TEXT NOT NULL, outcome TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS actions(key TEXT PRIMARY KEY, created REAL NOT NULL);
                CREATE INDEX IF NOT EXISTS audit_at ON audit(at);
                CREATE INDEX IF NOT EXISTS limits_until ON limits(until);
                CREATE INDEX IF NOT EXISTS actions_created ON actions(created);
            """)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def create_user(self, username, password, role, extension=""):
        if not USERNAME.fullmatch(username) or role not in ROLES:
            raise ValueError("Invalid username or role")
        if role == "operator" and not re.fullmatch(r"[0-9]{2,8}", extension):
            raise ValueError("Operators require an assigned extension")
        if extension and not re.fullmatch(r"[0-9]{2,8}", extension):
            raise ValueError("Invalid extension")
        encoded = password_hash(password)
        with self.connect() as db:
            return db.execute("INSERT INTO users(username,password,role,extension) VALUES(?,?,?,?)",
                              (username, encoded, role, extension)).lastrowid

    def authenticate(self, username, password):
        with self.connect() as db:
            user = db.execute("SELECT * FROM users WHERE username=? AND active=1", (username,)).fetchone()
        valid = verify_password(password, user["password"] if user else DUMMY_HASH)
        return self.public_user(user) if valid and user else None

    @staticmethod
    def public_user(row):
        return {key: row[key] for key in ("id", "username", "role", "extension")}

    def session(self, user_id):
        token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        now = time.time()
        with self.connect() as db:
            db.execute("DELETE FROM sessions WHERE touched < ? OR created < ?", (now - 1800, now - 28800))
            db.execute("INSERT INTO sessions VALUES(?,?,?,?,?)", (digest(token), user_id, csrf, now, now))
        return token, csrf

    def resolve(self, token, idle=1800, lifetime=28800):
        if not token or len(token) > 128:
            return None
        now = time.time()
        with self.connect() as db:
            row = db.execute("""SELECT u.*, s.csrf, s.created, s.touched FROM sessions s
                JOIN users u ON u.id=s.user_id WHERE s.token=? AND u.active=1""", (digest(token),)).fetchone()
            if not row:
                return None
            if row["touched"] < now - idle or row["created"] < now - lifetime:
                db.execute("DELETE FROM sessions WHERE token=?", (digest(token),))
                return None
            db.execute("UPDATE sessions SET touched=? WHERE token=?", (now, digest(token)))
        return {**self.public_user(row), "csrf": row["csrf"]}

    def logout(self, token):
        with self.connect() as db:
            db.execute("DELETE FROM sessions WHERE token=?", (digest(token),))

    def change_password(self, user_id, password):
        encoded = password_hash(password)
        with self.connect() as db:
            db.execute("UPDATE users SET password=? WHERE id=?", (encoded, user_id))
            db.execute("DELETE FROM sessions WHERE user_id=?", (user_id,))

    def disable(self, user_id):
        with self.connect() as db:
            db.execute("UPDATE users SET active=0 WHERE id=?", (user_id,))
            db.execute("DELETE FROM sessions WHERE user_id=?", (user_id,))

    def throttle(self, key, maximum, window):
        now = time.time()
        with self.connect() as db:
            # Take the write lock before reading so concurrent requests cannot lose increments.
            db.execute("BEGIN IMMEDIATE")
            db.execute("DELETE FROM limits WHERE until < ?", (now,))
            row = db.execute("SELECT hits FROM limits WHERE key=?", (digest(key),)).fetchone()
            if row and row["hits"] >= maximum:
                return False
            db.execute("""INSERT INTO limits VALUES(?,1,?) ON CONFLICT(key)
                          DO UPDATE SET hits=hits+1""", (digest(key), now + window))
            return True

    def audit(self, actor, action, target, outcome):
        # Never pass AMI responses, credentials, cookies or phone numbers here.
        with self.connect() as db:
            db.execute("INSERT INTO audit(at,actor,action,target,outcome) VALUES(?,?,?,?,?)",
                       (time.time(), actor[:64], action[:48], target[:64], outcome[:32]))
            db.execute("DELETE FROM audit WHERE at < ?", (time.time() - 90 * 86400,))

    def audits(self):
        with self.connect() as db:
            db.execute("DELETE FROM audit WHERE at < ?", (time.time() - 90 * 86400,))
            return [dict(row) for row in db.execute("SELECT * FROM audit ORDER BY id DESC LIMIT 100")]

    def claim_action(self, actor, key):
        with self.connect() as db:
            db.execute("DELETE FROM actions WHERE created < ?", (time.time() - 86400,))
            result = db.execute("INSERT OR IGNORE INTO actions VALUES(?,?)", (digest(str(actor)+":"+key), time.time()))
            return result.rowcount == 1

    def users(self):
        with self.connect() as db:
            return [dict(row) for row in db.execute("SELECT id,username,role,extension,active FROM users ORDER BY id")]
