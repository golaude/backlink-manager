"""Shared channel facts in PostgreSQL or offline SQLite, with transactional history."""

from __future__ import annotations

import hashlib
import os
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from library import BASE, ROOT, read_json

DATABASE = ROOT / "channels.sqlite3"
SEED = BASE / "references/registry.jsonl"
SCHEMA = """
CREATE TABLE IF NOT EXISTS channels (
    id TEXT PRIMARY KEY, domain TEXT UNIQUE NOT NULL, data TEXT NOT NULL,
    version INTEGER NOT NULL DEFAULT 1, updated TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS revisions (
    seq INTEGER PRIMARY KEY, channel_id TEXT NOT NULL REFERENCES channels(id),
    at TEXT NOT NULL, action TEXT NOT NULL, delta TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS channel_history ON revisions(channel_id,seq);
CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY,value TEXT NOT NULL);
"""


def dump(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def timestamp():
    return datetime.now().astimezone().isoformat(timespec="microseconds")


def new_id(host):
    return "site-" + hashlib.sha256(host.encode()).hexdigest()[:14]


def initialize(db):
    db.executescript(SCHEMA)
    version = str(SEED.stat().st_mtime_ns) + "-" + str(SEED.stat().st_size)
    if db.execute("SELECT value FROM metadata WHERE key='seed'").fetchone() == (
        version,
    ):
        return
    with db:
        with SEED.open(encoding="utf8") as source:
            for line in source:
                row = json.loads(line)
                db.execute(
                    "INSERT OR IGNORE INTO channels(id,domain,data) VALUES(?,?,?)",
                    (row["id"], row["domain"], line),
                )
        db.execute("INSERT OR REPLACE INTO metadata VALUES('seed',?)", (version,))


@contextmanager
def session():
    backend = os.environ.get("BACKLINK_DB", "sqlite")
    if backend == "postgresql":
        import psycopg

        with psycopg.connect(
            dbname=os.environ["PGDATABASE"],
            application_name="backlink-manager",
            connect_timeout=5,
            options="-c statement_timeout=30000 -c lock_timeout=10000",
        ) as db:
            yield db
        return
    if backend != "sqlite":
        raise ValueError("BACKLINK_DB 必须是 sqlite 或 postgresql")
    ROOT.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DATABASE, timeout=15)
    os.chmod(DATABASE, 0o600)
    try:
        db.execute("PRAGMA foreign_keys=ON")
        initialize(db)
        with db:
            yield db
    finally:
        db.close()


def execute(db, sql, parameters):
    """Only translate placeholders in the fixed queries below. Values stay bound."""
    if not isinstance(db, sqlite3.Connection):
        sql = sql.replace("?", "%s")
    return db.execute(sql, parameters)


def encoded(db, value):
    if isinstance(db, sqlite3.Connection):
        return dump(value)
    from psycopg.types.json import Jsonb

    return Jsonb(value, dumps=dump)


def decoded(value):
    return json.loads(value) if isinstance(value, str) else value


def modified(db):
    rows = db.execute("SELECT data FROM channels WHERE version>1 OR updated<>''")
    return (decoded(item) for (item,) in rows)


def unpack(item):
    if not item:
        return None
    data, version, updated = item
    return dict(decoded(data), version=version, updated=updated)


def records(db):
    return [
        unpack(row) for row in db.execute("SELECT data,version,updated FROM channels")
    ]


def find(db, key):
    return unpack(
        execute(
            db,
            "SELECT data,version,updated FROM channels WHERE id=? OR domain=?",
            (key, key),
        ).fetchone()
    )


def revisions(db, code):
    rows = execute(
        db,
        "SELECT at,action,delta FROM revisions WHERE channel_id=? ORDER BY seq DESC",
        (code,),
    )
    return [dict(at=t, action=a, changes=decoded(d)) for t, a, d in rows]


def save(db, old, new, action):
    changed = {
        k: [(old or {}).get(k), v]
        for k, v in new.items()
        if k not in ("version", "updated") and (old or {}).get(k) != v
    }
    if not changed and action == "发现":
        return old
    now = timestamp()
    data = encoded(db, {k: v for k, v in new.items() if k not in ("version", "updated")})
    if old:
        cur = execute(
            db,
            "UPDATE channels SET data=?,version=version+1,updated=? WHERE id=? AND version=?",
            (data, now, old["id"], old["version"]),
        )
        if not cur.rowcount:
            raise ValueError("资料已变更，请重新读取再更新")
    else:
        execute(
            db,
            "INSERT INTO channels(id,domain,data,updated) VALUES(?,?,?,?)",
            (new["id"], new["domain"], data, now),
        )
    execute(
        db,
        "INSERT INTO revisions(channel_id,at,action,delta) VALUES(?,?,?,?)",
        (new["id"], now, action, encoded(db, changed)),
    )
    return find(db, new["id"])


def overrides():
    return read_json(ROOT / "platforms.json", {})
