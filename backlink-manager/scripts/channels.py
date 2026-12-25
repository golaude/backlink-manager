"""Shared channel directory, project-aware filters and immutable review history."""

from __future__ import annotations
from collections import Counter, defaultdict
from datetime import date
import re
from library import SITES, FREE, domain, read_json
import registry_store as store
import channel_rules as rules


def by_key(db, key):
    if not isinstance(key, str) or not key.strip():
        raise ValueError("请输入编号或网站域名")
    key = key.strip().lower()
    row = store.find(db, key)
    if not row and "." in key:
        host = domain(rules.safe_url(key))
        row = store.find(db, host)
        if not row:
            for part in range(1, host.count(".")):
                candidate = store.find(db, host.split(".", part)[-1])
                if candidate and any(
                    domain(u) == host
                    for u in [candidate["url"], *candidate.get("aliases", [])]
                ):
                    return candidate
    return row


def required(db, key):
    row = by_key(db, key)
    if not row:
        raise ValueError("未找到该平台，请先登记")
    return row


def register(db, fields):
    if not isinstance(fields, dict):
        raise ValueError("请传入网站信息")
    data = fields.copy()
    origin = rules.clean_text(data.pop("origin", "新发现"), 240)
    if "://" in origin:
        origin = rules.safe_url(origin)
    if not origin or set(data) - {"name", "kind", "url", "tags", "notes"}:
        raise ValueError(
            "发现阶段只登记名称、类型、网址、标签、来源及线索，请另行核验规则"
        )
    data = rules.validate(data)
    if not data.get("url"):
        raise ValueError("缺少网站地址")
    url = data["url"]
    host = domain(url)
    old = by_key(db, host)
    if not old and host.partition(".")[0] in {
        "www",
        "submit",
        "list",
        "vendors",
        "seller",
        "vendorsupport",
        "directory",
        "tools",
        "add",
        "app",
        "help",
        "docs",
        "dashboard",
        "business",
        "launch",
    }:
        old = store.find(db, host.partition(".")[2])
    if old:
        row = old.copy()
        row["origins"] = list(dict.fromkeys([*old["origins"], origin]))
        row["aliases"] = sorted((set(old["aliases"]) | {url}) - {old["url"]})
        if old.get("provisional") and "name" in data:
            row.update(name=data["name"], provisional=False)
        if old["kind"] == "待分类" and "kind" in data:
            row["kind"] = data["kind"]
        evidence = [data.get("notes", ""), data.get("tags", "")]
        row["evidence"] = list(
            dict.fromkeys([*old["evidence"], *filter(None, evidence)])
        )
    else:
        row = {
            **rules.DEFAULT,
            "id": store.new_id(host),
            "domain": host,
            "name": host,
            "kind": "待分类",
            "origins": [origin],
            "aliases": [],
            "evidence": [],
            "provisional": "name" not in data,
            **data,
        }
    saved = store.save(db, old, row, "发现")
    return dict(
        id=saved["id"],
        domain=saved["domain"],
        created=not old,
        version=saved["version"],
    )


def add(data):
    bulk = isinstance(data, list)
    items = data if bulk else [data]
    if not items or len(items) > 10000:
        raise ValueError("单次请提交 1 到 10000 条记录")
    with store.session() as db:
        results = [register(db, x) for x in items]
    return (
        dict(
            created=sum(x["created"] for x in results),
            total=len(items),
            records=results,
        )
        if bulk
        else results[0]
    )


def change(db, key, data, version=None, action="核验"):
    old = required(db, key)
    if version is not None and (type(version) is not int or version != old["version"]):
        raise ValueError("平台已被更新，请刷新后再保存")
    row = rules.review(old, data)
    row["managed"] = True
    return store.save(db, old, row, action)


def update(key, data, version=None):
    with store.session() as db:
        return change(db, key, data, version)


def timeline():
    events = defaultdict(list)
    projects = []
    for file in sorted(SITES.glob("*/record.json")):
        record = read_json(file)
        projects.append(
            dict(
                site=record["site"],
                name=record.get("profile", {}).get("name", record["site"]),
                url=record["url"],
            )
        )
        for code, history in record["history"].items():
            for event in history:
                fields = {
                    k: event[k]
                    for k in (
                        "at",
                        "status",
                        "note",
                        "page",
                        "target",
                        "rel",
                        "result",
                        "due",
                        "scheduled",
                        "position",
                        "votes",
                        "facts",
                    )
                    if k in event
                }
                events[code].append(dict(site=record["site"], **fields))
    return projects, events


def summarize(data, events, project=""):
    r = rules.normalize(data)
    last = {e["site"]: e for e in events}
    statuses = Counter(e["status"] for e in last.values())
    r.update(
        live=statuses["live"],
        lost=statuses["lost"],
        failed=sum(statuses[s] for s in ("blocked", "failed", "rejected")),
        pending=sum(
            statuses[s]
            for s in ("verify", "scheduled", "submitted", "published", "uncertain")
        ),
        projects=len(last),
        project_status=last.get(project, {}).get("status", ""),
    )
    r["stale"] = (
        not r.get("checked")
        or (date.today() - date.fromisoformat(r["checked"])).days > 90
    )
    if events:
        recent = max(reversed(events), key=lambda e: e["at"])
        link = max(
            (e for e in reversed(events) if e["status"] == "live"),
            key=lambda e: e["at"],
            default={},
        )
        r.update(
            last_at=recent["at"],
            last_status=recent["status"],
            last_note=recent["note"],
            last_page=link.get("page", ""),
            last_rel=link.get("rel", ""),
            last_verified=link.get("at", ""),
        )
    return rules.priority(r)


def detail(key, project=""):
    with store.session() as db:
        row = required(db, key)
        revisions = store.revisions(db, row["id"])
    events = timeline()[1].get(row["id"], [])
    result = summarize(row, events, project)
    result.update(
        revisions=revisions,
        history=sorted(reversed(events), key=lambda e: e["at"], reverse=True),
    )
    return result


def all_rows(project=""):
    projects, events = timeline()
    if project and not any(x["site"] == project for x in projects):
        raise ValueError("未找到项目，先建档或指定已存的项目编号")
    with store.session() as db:
        rows = store.records(db)
    active = {}
    results = [summarize(row, events.get(row["id"], []), project) for row in rows]
    for row in results:
        if row.get("portal") and row["project_status"] not in ("", "ready", "skipped"):
            active[row["portal"].casefold()] = row["name"]
    for row in results:
        if not row["project_status"] and row.get("portal", "").casefold() in active:
            row["project_status"] = "shared"
            row["handled_by"] = active[row["portal"].casefold()]
    return results


def filter_rows(rows, filters):
    params = filters.copy()
    preset = params.pop("preset", "all")
    keywords = params.pop("q", "").casefold().split()
    unused = params.pop("unused", "0")
    project = params.pop("project", "")
    only_auto = params.pop("auto", "0")
    if only_auto not in {"0", "1"}:
        raise ValueError("自动投递筛选值只支持 0 或 1")
    order = params.pop("sort", "priority")
    if preset not in rules.PRESETS or order not in {"priority", "recent", "oldest"}:
        raise ValueError("筛选或排序条件无效")
    if unused not in {"0", "1"} or (unused == "1" and not project):
        raise ValueError("筛选未投平台需指定已建档项目")
    for field, value in params.items():
        if field not in {
            "kind",
            "observed",
            "board",
            "portal",
        } and value not in rules.CHOICES.get(field, []):
            raise ValueError("筛选字段或取值无效")
    subset = []
    for row in rows:
        if only_auto == "1" and not row["auto"]:
            continue
        if unused == "1" and row["project_status"] not in ("", "ready"):
            continue
        if project and (project.split("__")[0] in {row["domain"], domain(row["url"])}):
            continue
        if any(row.get(k) != v for k, v in params.items()) or not rules.matches(
            row, preset
        ):
            continue
        if keywords:
            haystack = " ".join(str(v) for v in row.values()).casefold()
            if any(word not in haystack for word in keywords):
                continue
        subset.append(row)
    if order == "recent":
        subset.sort(
            key=lambda r: max(r.get("last_at", ""), r["updated"], r.get("checked", "")),
            reverse=True,
        )
    elif order == "oldest":
        subset.sort(key=lambda r: r.get("checked", ""))
    else:
        subset.sort(
            key=lambda r: (
                not r["eligible"],
                -r["score"],
                r["quality"] == "低",
                r["domain"],
            )
        )
    if unused == "1":
        portals = set()
        unique = []
        for row in subset:
            group = row.get("portal", "").casefold()
            if group and group in portals:
                continue
            portals.add(group)
            unique.append(row)
        return unique
    return subset


def query(filters, full=False):
    params = filters.copy()
    limit = int(params.pop("limit", 20))
    offset = int(params.pop("offset", 0))
    if not 1 <= limit <= 100 or offset < 0:
        raise ValueError("每页 1 至 100 项，起始序号不得为负")
    rows = all_rows(params.get("project", ""))
    subset = filter_rows(rows, params)
    if full:
        return subset
    results = [
        {k: v for k, v in item.items() if k not in ("aliases", "evidence", "origins")}
        for item in subset[offset : offset + limit]
    ]
    return dict(
        matched=len(subset),
        total=len(rows),
        offset=offset,
        limit=limit,
        records=results,
    )


def options():
    rows = all_rows()
    counts = {p: sum(rules.matches(r, p) for r in rows) for p in rules.PRESETS}
    return dict(
        choices=rules.CHOICES,
        labels=rules.LABELS,
        presets=rules.PRESETS,
        counts=counts,
        kinds=sorted({r["kind"] for r in rows}),
        projects=timeline()[0],
        provisional=sum(bool(r.get("provisional")) for r in rows),
        unclassified=sum(r["kind"] == "待分类" for r in rows),
    )


def entry_mode(row, previous):
    if (
        row["stage"] in {"暂停", "失效", "排除"}
        or row["quality"] == "低"
        or row["price"] == "需付费"
    ):
        return "排除"
    if row["reciprocal"] == "必须":
        return "附加条件"
    if previous.get("mode") == "专项人工" or row["automation"] == "禁止自动":
        return "专项人工"
    if not rules.available(row):
        return "待核价"
    if row["review"] == "无需":
        return "免费发布"
    return (
        "免费排队"
        if row["review"] == "需要"
        else (previous.get("mode") if previous.get("mode") in FREE else "免费排队")
    )


def apply_catalog(platforms):
    """Project only reviewed records and changed rules into the submission library."""
    with store.session() as db:
        for item in store.modified(db):
            row = rules.normalize(item)
            code = row["id"]
            old = platforms.get(code, {})
            if not row.get("managed"):
                continue
            mode = entry_mode(row, old)
            template = dict(
                fit="按真实受众匹配",
                requirements="官网、名称、介绍与分类",
                notes="按最新核验要求提交",
                link="实投后复查",
                source=row["url"],
                checked=row.get("checked", ""),
            )
            platforms[code] = {
                k: row.get(k) or old.get(k) or fallback
                for k, fallback in {
                    **template,
                    "name": "",
                    "kind": "",
                    "url": "",
                    "id": "",
                    "mode": mode,
                }.items()
            }
            platforms[code]["mode"] = mode
    return platforms


def adapter_allowed(code):
    with store.session() as db:
        row = store.find(db, code)
    return bool(row and rules.automated(rules.normalize(row)))


def shortlist(picks):
    with store.session() as db:
        index = {k: store.find(db, k) for k in picks}
    _, events = timeline()
    return {k: summarize(v, events.get(k, [])) for k, v in index.items() if v}


def legacy_platform(row):
    """Mirror a validated single-entry edit made by the original platform command."""
    host = domain(row["url"])
    if host == "github.com":
        return
    with store.session() as db:
        old = by_key(db, host)
        if old and old["id"] != row["id"]:
            raise ValueError("该域名已存在，请用 review 更新编号 " + old["id"])
        if old is None:
            old = dict(
                id=row["id"], domain=host, origins=["本地登记"], aliases=[], evidence=[]
            )
        merged = rules.normalize({**old, **row, "managed": True})
        if row["mode"] in FREE:
            merged.update(
                stage="已核验",
                price="免费",
                review="需要" if row["mode"] == "免费排队" else "无需",
            )
            if merged["reciprocal"] == "未知":
                merged["reciprocal"] = "无需"
        else:
            merged.update(
                stage="排除" if row["mode"] == "排除" else "部分核验", price="未知"
            )
        store.save(db, old if old.get("version") else None, merged, "平台修订")


def record_outcome(
    record, path, platform, status, note, details, facts=None, version=None
):
    from library import add_event, save_json

    code = platform["id"]
    note = rules.clean_text(note)
    for key in ("page", "target"):
        if details.get(key):
            details[key] = rules.safe_url(details[key])
    if details.get("rel"):
        details["rel"] = rules.clean_text(details["rel"], 100)
    event = add_event(record, platform, status, note, **details)
    if facts:
        with store.session() as db:
            change(db, code, facts, version, "投稿后复核")
            event["facts"] = facts
            save_json(path, record)
    else:
        save_json(path, record)
    return event


def outcome(key, body):
    from library import catalog

    params = body.copy()
    project = params.pop("project", "")
    status = params.pop("status", "")
    note = params.pop("note", "")
    version = params.pop("version", None)
    facts = params.pop("facts", None)
    if set(params) - {
        "page",
        "target",
        "rel",
        "scheduled",
        "due",
        "expires",
    } or not all(isinstance(x, str) for x in params.values()):
        raise ValueError("结果字段不正确")
    if not re.fullmatch(r"[a-z0-9.-]+(?:__[a-z0-9-]+)?", project) or ".." in project:
        raise ValueError("请选择已建档项目")
    path = SITES / project / "record.json"
    record = read_json(path)
    if not record or record["site"] != project:
        raise ValueError("请先建立产品资料")
    platforms = catalog()
    if key not in platforms:
        raise ValueError("先核验该平台，待核验线索不能直接投递")
    result = record_outcome(
        record, path, platforms[key], status, note, params, facts, version
    )
    return result
