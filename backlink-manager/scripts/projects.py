"""Register projects without publishing, overwriting profiles or creating submissions."""

from datetime import date, datetime
from urllib.parse import urlsplit

import project_store
from library import catalog, plan, save_profile


def summary(record):
    return dict(
        site=record["site"],
        url=record["url"],
        name=record.get("profile", {}).get("name")
        or record.get("name")
        or record["site"],
        has_profile="profile" in record,
    )


def listing():
    return [summary(record) for record in project_store.records()]


def create(site, url, name, profile):
    record = project_store.read(site)
    if record is not None:
        stored, requested = urlsplit(record["url"]), urlsplit(url)
        if (stored.path.rstrip("/"), stored.query) != (
            requested.path.rstrip("/"),
            requested.query,
        ):
            raise ValueError(
                "同域名项目已使用其他路径，请使用原网址或为独立项目指定 key"
            )
        return dict(created=False, **summary(record))
    record = dict(
        site=site,
        url=url,
        history={},
        name=name or site,
        updated=datetime.now().astimezone().isoformat(timespec="seconds"),
    )
    if profile is not None:
        save_profile(record, profile, catalog())
    project_store.insert(record)
    return dict(created=True, **summary(record))


def detail(site):
    record = project_store.read(site)
    if record is None:
        raise ValueError("未找到项目")
    tasks = [_public_entry(row) for row in plan(record, catalog())]
    return dict(
        **summary(record),
        tasks=tasks,
        follow_up=[
            row for row in tasks if row.get("due", "9999") <= date.today().isoformat()
        ],
        history={
            code: [_public_entry(event) for event in entries]
            for code, entries in record["history"].items()
        },
    )


def _public_entry(entry):
    fields = (
        "code",
        "platform",
        "status",
        "state",
        "at",
        "note",
        "scheduled",
        "page",
        "target",
        "rel",
        "expires",
        "due",
        "position",
        "votes",
    )
    return {key: entry[key] for key in fields if key in entry}
