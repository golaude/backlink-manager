"""Project files shared by the service and CLI under the same directory lock."""

from library import SITES, read_json, save_json


def read(site):
    return read_json(SITES / site / "record.json")


def records():
    for path in sorted(SITES.glob("*/record.json")):
        yield read_json(path)


def insert(record):
    # All HTTP and CLI writers take the shared BACKLINK_HOME/.lock exclusively.
    path = SITES / record["site"] / "record.json"
    if path.exists():
        raise ValueError("项目已存在，请刷新后重试")
    save_json(path, record)
