"""One-time import from an immutable SQLite snapshot into an empty PostgreSQL DB."""

import argparse
from contextlib import closing
from itertools import zip_longest
import json
from pathlib import Path
import sqlite3
import sys

import psycopg

TABLES = {
    "channels": ("id, domain, data, version, updated", "id", 2),
    "revisions": ("seq, channel_id, at, action, delta", "seq", 4),
    "metadata": ("key, value", "key", None),
    "audit_checks": ("batch, id, phase, finished, version, report", "batch, id", 5),
}


def import_snapshot(source, destination):
    destination.execute(Path(__file__).with_name("schema.sql").read_text(encoding="utf8"))
    for name, (columns, _, _) in TABLES.items():
        with destination.cursor() as cursor:
            with cursor.copy(f"COPY {name} ({columns}) FROM STDIN") as copier:
                for row in source.execute(f"SELECT {columns} FROM {name}"):
                    copier.write_row(row)
    destination.execute(
        "SELECT setval(pg_get_serial_sequence('revisions', 'seq'), "
        "coalesce(max(seq), 1), max(seq) IS NOT NULL) FROM revisions"
    )


def compare(source, destination):
    counts = {}
    for name, (columns, key, position) in TABLES.items():
        query = f"SELECT {columns} FROM {name} ORDER BY {key}"
        count = 0
        with destination.cursor(name="verify_" + name) as cursor:
            cursor.execute(query)
            for original, copied in zip_longest(source.execute(query), cursor):
                count += 1
                if original is None or copied is None:
                    raise ValueError(f"表 {name} 的记录数不一致")
                expected = list(original)
                if position is not None and expected[position] is not None:
                    expected[position] = json.loads(expected[position])
                if tuple(expected) != copied:
                    raise ValueError(f"表 {name} 第 {count} 行内容不一致")
        counts[name] = count
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    uri = args.source.resolve().as_uri() + "?mode=ro&immutable=1"
    with closing(sqlite3.connect(uri, uri=True)) as source, psycopg.connect() as destination:
        if source.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ValueError("SQLite 完整性校验失败")
        if source.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("SQLite 外键校验失败")
        if args.verify_only:
            destination.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        else:
            import_snapshot(source, destination)
        counts = compare(source, destination)
    json.dump(counts, sys.stdout)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
