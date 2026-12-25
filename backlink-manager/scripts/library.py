"""Local backlink library and per-site event history, using only the standard library."""

from __future__ import annotations

import csv
import json
import os
import re
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlsplit, urlunsplit

BASE = Path(__file__).resolve().parents[1]
ROOT = (
    Path(os.environ.get("BACKLINK_HOME", "~/Documents/外链管理")).expanduser().resolve()
)
SITES = ROOT / "sites"
FREE = ("免费发布", "免费排队")
MODES = (*FREE, "待核价", "专项人工", "附加条件", "排除")
STATES = dict(
    ready="待提交",
    active="处理中",
    uncertain="结果待核实",
    verify="待验证",
    draft="已建草稿",
    submitted="已提交待审",
    published="产品已上线，待查外链",
    scheduled="已排期",
    live="已查到外链",
    blocked="需协助",
    failed="失败",
    rejected="被拒",
    skipped="跳过",
    lost="已失效",
)
REVIEW_DAYS = dict(
    active=0,
    draft=3,
    published=0,
    uncertain=1,
    verify=0,
    submitted=7,
    live=30,
    blocked=3,
    failed=3,
)
FIELDS = dict(
    name="产品名称",
    summary="中文定位",
    audience="目标用户",
    pricing="定价",
    categories="分类",
    tags="关键词",
    features="功能",
    tagline="一句话",
    tagline_short="短标题",
    short="短介绍",
    medium="中介绍",
    long="详细介绍",
    sources="依据",
    media="素材及图注",
    missing="待补信息",
)
LISTS = {"categories", "tags", "features", "sources", "media", "missing"}


def checked_url(value):
    if not isinstance(value, str) or re.search(r"[\s\\<>\x00-\x1f]", value):
        raise ValueError("请输入公开网页地址")
    parsed = urlsplit(value if "://" in value else "https://" + value)
    host = (parsed.hostname or "").lower().rstrip(".").encode("idna").decode()
    if (
        parsed.scheme not in {"https", "http"}
        or parsed.username is not None
        or parsed.port not in (None, 80 if parsed.scheme == "http" else 443)
        or not re.fullmatch(r"[a-z0-9][a-z0-9.-]*\.[a-z0-9-]+", host)
        or ".." in host
    ):
        raise ValueError("仅接收无登录凭据的公开网站地址")
    return urlunsplit((parsed.scheme, host, parsed.path or "/", parsed.query, ""))


def domain(url):
    return urlsplit(checked_url(url)).hostname.removeprefix("www.")


def site_key(url, key=None):
    if key and not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", key):
        raise ValueError("同域项目的别名请用小写字母、数字或连字符")
    return domain(url) + ("__" + key if key else "")


def unique_key(url):
    host = domain(url)
    if host in {"github.com", "reddit.com"}:
        return (
            host + "/" + "/".join(urlsplit(url).path.lower().strip("/").split("/")[:2])
        )
    return host


def write_file(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        dir=path.parent, delete=False, mode="w", encoding="utf8"
    ) as tmp:
        tmp.write(content)
    os.replace(tmp.name, path)


def save_json(path, obj):
    write_file(path, json.dumps(obj, ensure_ascii=False, indent=2) + "\n")


def read_json(path, default=None):
    return json.loads(path.read_text(encoding="utf8")) if path.exists() else default


def catalog(changes=None):
    with (BASE / "references/platforms.tsv").open(encoding="utf8") as source:
        reader = csv.DictReader(source, delimiter="\t")
        fields = set(reader.fieldnames)
        platforms = {}
        for row in reader:
            if row["id"] in platforms:
                raise ValueError("平台编号重复")
            platforms[row["id"]] = row
    updates = read_json(ROOT / "platforms.json", {}) if changes is None else changes
    seen = {}
    for code, row in {**platforms, **updates}.items():
        if (
            set(row) != fields
            or not all(isinstance(v, str) and v.strip() for v in row.values())
            or not re.fullmatch("[a-z0-9-]+", code)
            or row["id"] != code
            or row["mode"] not in MODES
        ):
            raise ValueError(f"检查平台 {code} 的字段、编号和模式")
        if date.fromisoformat(row["checked"]) > date.today():
            raise ValueError("不能用未来日期作为核查日")
        checked_url(row["source"])
        key = unique_key(row["url"])
        if key in seen:
            raise ValueError(f"入口与 {seen[key]} 重复")
        if code in platforms and key != unique_key(platforms[code]["url"]):
            raise ValueError("不能把现有编号改到另一平台")
        seen[key] = code
        platforms[code] = row
    from channels import apply_catalog

    return apply_catalog(platforms) if changes is None else platforms


def patch_platform(row):
    path = ROOT / "platforms.json"
    overrides = read_json(path, {})
    code = row["id"]
    prior = catalog().get(code, {})
    if prior and (
        "checked" not in row
        or unique_key(prior["url"]) != unique_key(row.get("url", prior["url"]))
    ):
        raise ValueError("更新需要实际核查日，不能复用编号更换平台")
    overrides[code] = {**prior, **row}
    result = catalog(overrides)
    from channels import legacy_platform

    legacy_platform(result[code])
    save_json(path, overrides)
    return catalog()


def validate_drafts(drafts, platforms):
    if not isinstance(drafts, dict):
        raise ValueError("per_platform 必须是按平台编号分类的对象")
    for code, draft in drafts.items():
        if (
            code not in platforms
            or not isinstance(draft, dict)
            or set(draft) - {"fields", "missing"}
        ):
            raise ValueError("检查专用文案和平台编号")
        fields = draft.get("fields", {})
        missing = draft.get("missing", [])
        if (
            not isinstance(fields, dict)
            or not isinstance(missing, list)
            or not all(isinstance(v, str) for v in missing)
        ):
            raise ValueError("专用字段需为对象，待补信息需为列表")
        for key, value in fields.items():
            if key in {"website", "name", "url", "password", "token", "cookie"}:
                raise ValueError("专用文案不能修改身份或储存登录信息")
            if key in LISTS:
                if not isinstance(value, list) or not all(
                    isinstance(item, str) for item in value
                ):
                    raise ValueError(f"检查 {code} 的 {key} 列表")
            elif not isinstance(value, str) or not value.strip():
                raise ValueError(f"检查 {code} 的 {key} 文本")


def save_profile(record, info, platforms):
    for field in FIELDS:
        value = info.get(field)
        if field in LISTS:
            if (
                not isinstance(value, list)
                or not all(isinstance(v, str) and v.strip() for v in value)
                or (field not in {"media", "missing"} and not value)
            ):
                raise ValueError(f"检查列表字段 {field}")
        elif not isinstance(value, str) or not value.strip():
            raise ValueError(f"需要填写 {field}")
    picks = info["recommend"]
    if not isinstance(picks, dict):
        raise ValueError("recommend 应按平台编号列出匹配理由")
    for code, reason in picks.items():
        if (
            code not in platforms
            or platforms[code]["mode"] not in FREE
            or not isinstance(reason, str)
            or not reason.strip()
        ):
            raise ValueError(f"{code} 不属于免费通道或缺少推荐理由")
    drafts = info.get("per_platform", {})
    validate_drafts(drafts, platforms)
    record["profile"] = {k: info[k] for k in (*FIELDS, "recommend")}
    record["profile"]["per_platform"] = drafts
    record["updated"] = datetime.now().astimezone().isoformat(timespec="seconds")


def latest(record, code):
    return (record["history"].get(code) or [{}])[-1]


def plan(record, platforms):
    picks = record.get("profile", {}).get("recommend", {})
    from channels import shortlist

    candidates = shortlist(dict.fromkeys([*record["history"], *picks]))
    handled = {
        candidates[c]["portal"].casefold(): c
        for c in record["history"]
        if candidates.get(c, {}).get("portal")
        and latest(record, c).get("status") not in {"ready", "skipped"}
    }
    ordered = sorted(picks, key=lambda c: -candidates.get(c, {}).get("score", 0))
    for code in dict.fromkeys(
        [*(c for c in record["history"] if c not in picks), *ordered]
    ):
        last = latest(record, code)
        row = dict(last or {"status": "ready", "note": picks[code]})
        platform = platforms[code]
        shared = candidates.get(code, {}).get("portal", "").casefold()
        if shared and row["status"] == "ready":
            if shared in handled and handled[shared] != code:
                row.update(
                    status="blocked",
                    note="共用投稿入口，先检查 " + handled[shared] + " 的记录",
                )
            else:
                handled[shared] = code
        if row["status"] == "ready" and platform["mode"] not in FREE:
            row.update(status="blocked", note="平台条件已变，暂停并复核")
        row.update(code=code, platform=platform["name"], state=STATES[row["status"]])
        yield row


def follow_up(event):
    status = event["status"]
    today = date.today()
    scheduled = event.get("scheduled")
    if status == "scheduled" and not scheduled:
        raise ValueError("排期需要 --scheduled，使用 YYYY-MM-DD")
    if scheduled:
        date.fromisoformat(scheduled)
    if status == "scheduled":
        event.setdefault("due", scheduled)
    if status in REVIEW_DAYS:
        event.setdefault("due", str(today + timedelta(days=REVIEW_DAYS[status])))
    if event.get("due"):
        date.fromisoformat(event["due"])
    if event.get("expires"):
        expiry = date.fromisoformat(event["expires"])
        if status == "live" and expiry < today:
            raise ValueError("已过期，请先确认新有效期或记录失效")
        if status == "live":
            reminder = expiry - timedelta(days=7)
            event["due"] = min(
                event["due"], str(reminder if reminder > today else expiry)
            )


def public_listing_path(page, platform):
    path = urlsplit(page).path.rstrip("/").lower()
    if platform["id"] == "ababtools" and not path and domain(page) == "ababtools.com":
        # The directory, archives and private form all share the root path.
        query = parse_qs(urlsplit(page).query, keep_blank_values=True)
        if query == {"plugin": ["emtools"]}:
            return True
        return (
            query.get("plugin") == ["emtools"]
            and query.get("view") == ["archive"]
            and set(query) <= {"plugin", "view", "year", "month"}
            and all(
                len(query[k]) == 1 and query[k][0].isdigit()
                for k in query
                if k in {"year", "month"}
            )
        )
    form_path = urlsplit(checked_url(platform["url"])).path.rstrip("/").lower()
    return bool(path and path != form_path)


def verify_editorial_url(code, page, expected):
    location = {
        "postlaunchkit": ("postlaunchkit.com", "directory"),
        "neuronfeed": ("neuronfeed.com", "startups"),
        "launchsignal": ("launchsignal.ai", "l"),
    }
    if code not in location:
        return
    host, folder = location[code]
    address = urlsplit(page)
    if (
        address.scheme != "https"
        or address.hostname != host
        or address.query
        or not re.fullmatch("/" + folder + "/[a-zA-Z0-9_-]+/?", address.path)
        or (expected and expected.rstrip("/") != page.rstrip("/"))
    ):
        raise ValueError("需要对应的公开产品详情页，不能用审核回执或其他产品页")


def validate_live(record, platform, event):
    page = checked_url(event["page"])
    target = checked_url(event["target"])
    host = domain(platform["url"])
    if not (domain(page) == host or domain(page).endswith("." + host)):
        raise ValueError("公开结果页应位于该平台")
    path = urlsplit(page).path.rstrip("/").lower()
    verify_editorial_url(platform["id"], page, event.get("result"))
    if host == "github.com" and platform["id"].startswith("topic-"):
        repository = "/" + platform["name"].lower()
        if domain(page) != host or path != repository or urlsplit(page).query:
            raise ValueError(
                "专题需要该仓库默认分支的公开首页，不能用其他仓库、分支或提案证明收录"
            )
    if not public_listing_path(page, platform) or (
        host == "github.com" and re.search(r"/(issues|pull)/[0-9]+$", path)
    ):
        raise ValueError(
            "首页、投稿表单或仓库回执不能证明已收录，请提供含项目链接的公开页"
        )
    if (
        domain(page) == domain(record["url"])
        or domain(target) != domain(record["url"])
        or path.rsplit("/", 1)[-1]
        in {"submit", "login", "thanks", "thank-you", "checkout", "payment"}
    ):
        raise ValueError("需要独立公开页和指向当前项目的实际链接，不能使用表单或回执")
    if "__" in record["site"] and not same_project_path(record["url"], target):
        raise ValueError("目标路径不匹配该同域项目")
    event.update(page=page, target=target, rel=event.get("rel", "未知"))


def same_project_path(url, target):
    prefix = urlsplit(url).path.rstrip("/") + "/"
    return (urlsplit(target).path.rstrip("/") + "/").startswith(prefix)


def add_event(record, platform, status, note, **details):
    code = platform["id"]
    previous = latest(record, code)
    old = previous.get("status")
    if status not in STATES or not note.strip():
        raise ValueError("请提供状态与处理依据")
    if status in {"active", "ready"} and platform["mode"] not in FREE:
        raise ValueError("当前不是免费通道，先复核官方规则")
    if status == "active" and (
        old not in {None, "ready"}
        or (old is None and code not in record.get("profile", {}).get("recommend", {}))
    ):
        raise ValueError("只能开始待提交项，请先核查历史，避免重复提交")
    if status == "ready" and old in {
        "active",
        "draft",
        "published",
        "submitted",
        "live",
        "scheduled",
        "verify",
        "uncertain",
    }:
        raise ValueError("该项已有进展，先核实原提交结果")
    if old == "live" and status not in {"live", "lost"}:
        raise ValueError("已核实外链只能复核或确认失效")
    if status == "lost" and old not in {"live", "lost"}:
        raise ValueError("只有曾上线的外链才能标记失效")
    event = dict(
        status=status,
        note=note.strip(),
        at=datetime.now().astimezone().isoformat(timespec="seconds"),
    )
    for key in (
        "tool_id",
        "queue_id",
        "handle",
        "result",
        "position",
        "votes",
        "observed",
    ):
        if key in previous:
            event[key] = previous[key]
    if status in {"scheduled", "published", "live", "lost"}:
        for key in ("scheduled", "expires"):
            if previous.get(key):
                event[key] = previous[key]
    event.update({k: v for k, v in details.items() if v})
    if status == "live":
        validate_live(record, platform, event)
    elif "page" in event or "target" in event or "rel" in event:
        raise ValueError("公开链接仅用于已验证的 live 状态")
    if status == "lost":
        event.update({k: previous[k] for k in ("page", "target", "rel")})
    follow_up(event)
    record["history"].setdefault(code, []).append(event)
    return event
