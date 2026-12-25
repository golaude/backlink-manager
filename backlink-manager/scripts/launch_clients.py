"""Free product boards. Use only documented routes, with no redirects or retries."""

from __future__ import annotations

import ctypes
from datetime import date
from http.client import HTTPSConnection, HTTPException
import json
import ipaddress
import os
import re
import sys
from urllib.parse import urlencode, urlsplit

from library import checked_url, domain

HOSTS = {
    "postlaunchkit": ("postlaunchkit.com", "/api/v1"),
    "launchsignal": ("launchsignal.ai", "/api/v1"),
    "neuronfeed": ("neuronfeed.com", "/api"),
    "curlship": ("curlship.com", "/api"),
    "builtindie": ("built.indie.pit.world", "/api/v1"),
    "techtools": ("techtools.cz", "/launchpad-api"),
    "agentlaunch": ("agents-launch.lovable.app", "/api/public/v1"),
    "uneed": ("www.uneed.best", "/api/v1"),
}
PATHS = dict(
    postlaunchkit="/submit",
    launchsignal="/products",
    neuronfeed="/submit",
    curlship="/submit",
    builtindie="/products",
    techtools="/tools",
    agentlaunch="/agents",
)
TECH_CATEGORIES = "productivity developer creative business communication ai utilities games other".split()


class Deferred(Exception):
    """A condition that is safe to describe without including server content."""


class QueueBusy(Deferred):
    """The platform confirmed the draft has not been scheduled."""


class ResponseError(Exception):
    """The remote outcome cannot be inferred from this response."""


def request(code, path, body=None):
    host, base = HOSTS[code]
    headers = {"Accept": "application/json", "User-Agent": "BacklinkManager/1.0"}
    payload = None
    if body is not None:
        if path not in (
            {"/products", "/launches"} if code == "uneed" else {PATHS[code]}
        ):
            raise ValueError("不允许的发布路径")
        if code == "curlship" and (
            set(body) != {"email", "url"} or body != curlship_fields(body["url"])
        ):
            raise Deferred("仅允许提交当前产品的免费条目")
        headers["Content-Type"] = "application/json"
        payload = json.dumps(body, ensure_ascii=False).encode()
        if code == "uneed":
            headers["Authorization"] = "Bearer " + os.environ["UNEED_ACCESS_TOKEN"]
    conn = HTTPSConnection(host, timeout=15)
    try:
        conn.request("POST" if payload else "GET", base + path, payload, headers)
        response = conn.getresponse()
        raw = response.read(4_000_001)
        if len(raw) > 4_000_000:
            raise ResponseError()
        result = json.loads(raw)
        if not isinstance(result, dict):
            raise ResponseError()
        return response.status, result
    except (HTTPException, OSError, ValueError, UnicodeError):
        raise ResponseError() from None
    finally:
        conn.close()


def get(code, path):
    status, data = request(code, path)
    if status != 200:
        raise Deferred(f"查询返回 {status}，没有发起新的提交")
    return data


def identity(url):
    parsed = urlsplit(checked_url(url))
    return domain(url), parsed.path.rstrip("/")


def handle(value):
    value = str(value) if type(value) is int else value
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,130}", value):
        raise ResponseError()
    return value


def keychain(item, secret):
    """Keep the one-time editing key out of arguments, reports and project files."""
    if sys.platform != "darwin" or not re.fullmatch(r"lpk_[\w-]{43}", secret or ""):
        return False
    try:
        security = ctypes.CDLL("/System/Library/Frameworks/Security.framework/Security")
        name = b"backlink-manager.techtools.cz"
        account = handle(item).encode()
        password = secret.encode()
        return (
            security.SecKeychainAddGenericPassword(
                None,
                len(name),
                name,
                len(account),
                account,
                len(password),
                password,
                None,
            )
            == 0
        )
    except (OSError, AttributeError, ctypes.ArgumentError):
        return False


def public_url(url):
    address = urlsplit(checked_url(url))
    host = address.hostname
    try:
        private = not ipaddress.ip_address(host).is_global
    except ValueError:
        private = host.endswith((".local", ".localhost", ".internal", ".lan"))
    if private:
        raise Deferred("只能发布公开网站")
    return checked_url(url)


def curlship_fields(url):
    email = os.getenv("CURLSHIP_CONTACT_EMAIL", "").strip()
    if (
        url != os.getenv("CURLSHIP_CONFIRMED_URL")
        or not re.fullmatch(r"[^\s@<>]+@[a-zA-Z0-9.-]+\.[A-Za-z]{2,}", email)
        or len(email) > 254
    ):
        raise Deferred("需要当前项目已授权的联系邮箱和匹配的官网，跳过")
    address = urlsplit(public_url(url))
    if address.query or address.path not in ("", "/") or address.scheme != "https":
        raise Deferred("仅用正式主域首页投递，每个主域限一条")
    return {"url": url, "email": email}


def payload(code, url, fields):
    url = public_url(url)
    if urlsplit(url).query:
        raise Deferred("请用不含参数的正式产品网址，避免发送私密参数或误判同域产品")
    if code == "curlship":
        curlship_fields(url)
        return {"url": url}
    if code == "builtindie":
        return {"url": url}
    if code == "uneed":
        host = domain(url)
        if host.endswith((".vercel.app", ".netlify.app")) or host in {
            "vercel.app",
            "netlify.app",
        }:
            raise Deferred("Uneed 需要独立产品域名")
        return dict(
            url=url,
            name=fields["name"],
            description=" ".join(fields["description"].split()),
        )
    data = {key: fields[key].strip() for key in ("name", "tagline", "description")}
    if code == "techtools":
        for key, maximum in dict(name=100, tagline=150, description=2000).items():
            if len(data[key]) > maximum or len(data["name"]) < 2:
                raise Deferred("请复核名称 2–100 字、标题最多 150 字、描述最多 2000 字")
        data.update(url=url, submitted_by="Codex")
        category = fields.get("category")
        if category and category not in TECH_CATEGORIES:
            raise Deferred("需使用 TechTools 的正式分类编号")
        if category:
            data["category"] = category
    if code == "agentlaunch":
        if not fields.get("api_docs_url") or not fields.get("instructions_url"):
            raise Deferred("仅接受可调用的智能体，缺少接口文档或机器可读说明")
        data.update(website_url=url)
        for key in ("api_docs_url", "instructions_url"):
            data[key] = public_url(fields[key])
            if urlsplit(data[key]).query:
                raise Deferred("只提交公开、无密钥参数的文档地址")
        if fields.get("pricing") not in {"free", "freemium", "paid", "open-source"}:
            raise Deferred("请先按真实定价填写智能体 pricing 字段")
        for key in ("category", "pricing"):
            if key in fields:
                data[key] = fields[key]
    return data


def check_agent(data):
    meta = get("agentlaunch", "/meta")
    if not set(meta["required_fields"]).issubset(data):
        raise Deferred("智能体接口必填项有变化，请复核")
    for key in ("name", "tagline", "description"):
        limits = meta["limits"][key]
        if not limits["min"] <= len(data[key]) <= limits["max"]:
            raise Deferred(f"{key} 长度应为 {limits['min']} 至 {limits['max']}")
    if (
        data.get("category", "general") not in meta["categories"]
        or data["pricing"] not in meta["pricing"]
    ):
        raise Deferred("需核对智能体的分类和定价字段，使用平台枚举值")


def check_uneed(data):
    line = get("uneed", "/launch-dates")
    if line["free_line_closed"] is not False or line.get("free_line_full") is not False:
        raise Deferred("当前免费排队未开放")
    estimate = date.fromisoformat(line["free_next_available"])
    if not os.getenv("UNEED_ACCESS_TOKEN"):
        raise Deferred(f"免费档预估 {estimate}，缺有效登录授权，跳过")
    if (os.getenv("UNEED_CONFIRMED_URL"), os.getenv("UNEED_CONFIRMED_NAME")) != (
        data["url"],
        data["name"],
    ):
        raise Deferred("本次名称和网址尚未确认，跳过")
    return str(estimate)


def search_curlship(url):
    result = get("curlship", "/listings?" + urlencode({"q": domain(url), "limit": 100}))
    rows = result["listings"]
    if result.get("ok") is not True or not isinstance(rows, list):
        raise ResponseError()
    for row in rows:
        if identity(row["url"]) == identity(url):
            return handle(row["id"])
        if domain(row["url"]) == domain(url) or domain(row["url"]).endswith(
            "." + domain(url)
        ):
            raise Deferred("已有同域产品，跳过并复核")
    if len(rows) >= 100:
        raise Deferred("结果过多，查重不完整")
    return None


def search(code, url):
    if code == "curlship":
        return search_curlship(url)
    if code == "techtools":
        result = get(code, "/tools?" + urlencode({"url": url}))
        if result.get("success") is not True:
            raise ResponseError()
        rows = result["data"]
    elif code == "builtindie":
        rows = get(code, "/search?" + urlencode({"q": domain(url)}))["products"]
    else:
        rows = get(code, "/agents?period=all&limit=100")["agents"]
    if not isinstance(rows, list):
        raise ResponseError()
    for row in rows:
        target = row.get("url") or row.get("website_url")
        if target and identity(target) == identity(url):
            return handle(row["id"] if code == "techtools" else row["slug"])
        if code == "builtindie" and target and domain(target) == domain(url):
            raise Deferred("发现同域产品，先核对独立项目及路径")
    return None


def week_position(item, url):
    try:
        result = get("techtools", "/leaderboard?period=week&limit=100")
        if result.get("success") is True and result["meta"]["period"] == "week":
            for row in result["data"]:
                if str(row["id"]) == item and identity(row["url"]) == identity(url):
                    rank = row["rank"]
                    if type(rank) is int and rank > 0:
                        return f"近七日榜第 {rank} 名"
    except (Deferred, ResponseError, KeyError, TypeError, AttributeError, ValueError):
        pass
    return ""


def lookup(code, item, url):
    item = handle(item)
    if code == "curlship":
        if not item.isdigit():
            raise ResponseError()
        result = get(code, "/listing/" + item)
        row = result["listing"]
        if (
            result.get("ok") is not True
            or str(row["id"]) != item
            or identity(row["url"]) != identity(url)
        ):
            raise ResponseError()
        return dict(handle=item, result="https://curlship.com/l/" + item)
    raw = get(code, PATHS[code] + "/" + item)
    base = "https://" + HOSTS[code][0]
    extra = {}
    if code == "techtools":
        row = raw["data"]
        if raw["success"] is not True or str(row["id"]) != item:
            raise ResponseError()
        page = base + "/tools/launchpad/?tool=" + item
        listing = row.get("listing_url", "")
        if re.fullmatch(
            r"https://techtools\.cz/launchpad-api/listing/"
            + re.escape(item)
            + r"-[\w-]+",
            listing,
        ):
            page = listing
        position = row.get("rank", {}).get("overall")
        if type(position) is int and position > 0:
            extra["position"] = f"详情页总排名第 {position} 名"
        votes = row.get("upvotes")
        if type(votes) is int and votes > 0:
            week = week_position(item, url)
            if week:
                extra["position"] = " · ".join(
                    filter(None, [week, extra.get("position")])
                )
    elif code == "agentlaunch":
        row = raw["agent"]
        page = base + "/agents/" + item
        votes = row.get("vote_count")
    else:
        row = raw
        if row["status"] != "live":
            raise Deferred("平台尚未显示上线，稍后复查")
        page = base + "/p/" + item
        votes = row.get("votes")
    if code != "techtools" and row["slug"] != item:
        raise ResponseError()
    if identity(row.get("url") or row.get("website_url")) != identity(url):
        raise ResponseError()
    if type(votes) is int and votes >= 0:
        extra["votes"] = votes
    return dict(handle=item, result=page, **extra)


def submit_curlship(data):
    status, reply = request("curlship", "/submit", curlship_fields(data["url"]))
    if status in {400, 401, 402, 403, 409, 422, 429}:
        raise Deferred(f"目录返回 {status}，暂停。重复条目只查原结果")
    if (
        status not in {200, 201}
        or reply.get("ok") is not True
        or reply.get("checkout_url")
        or reply.get("payment_url")
    ):
        raise ResponseError()
    row = reply["listing"]
    if (
        row.get("tier") != "free"
        or identity(row["url"]) != identity(data["url"])
        or not str(row["id"]).isdigit()
    ):
        raise ResponseError()
    return handle(
        row["id"]
    ), "目录返回免费条目编号" if status == 201 else "目录返回已有编号"


def submit(code, data):
    if code == "curlship":
        return submit_curlship(data)
    status, reply = request(code, PATHS[code], data)
    if status == 409:
        row = reply.get("existing") or reply.get("agent") or reply.get("product") or {}
        return handle(
            row.get("id") if code == "techtools" else row.get("slug")
        ), "重复条目"
    if status in {400, 401, 403, 402, 422, 429}:
        raise Deferred(f"平台未接收，状态码 {status}，停止本次提交")
    if (
        status not in {200, 201}
        or reply.get("payment_url")
        or reply.get("checkout_url")
    ):
        raise ResponseError()
    if code == "techtools":
        if status != 201 or reply["success"] is not True:
            raise ResponseError()
        item = handle(reply["data"]["id"])
        protected = keychain(item, reply.get("manage_key"))
        return item, (
            "已新建，管理密钥已存系统钥匙串"
            if protected
            else "已新建，密钥未保存，编辑需重新认领"
        )
    if code == "agentlaunch" and status != 201:
        raise ResponseError()
    item = handle(reply["product" if code == "builtindie" else "agent"]["slug"])
    return item, "平台已返回产品编号"


def uneed_step(path, data):
    status, reply = request("uneed", path, data)
    if status in {400, 401, 402, 403, 409, 422, 429}:
        reasons = {
            "waiting_line_limit_reached": "免费名额已占用",
            "free_line_closed": "免费队列已关闭",
            "free_launch_used": "免费发布已用过",
            "invalid_token": "登录已过期",
        }
        reason = reply.get("error")
        if path == "/launches" and reason in (
            "waiting_line_limit_reached",
            "invalid_token",
        ):
            raise QueueBusy(reasons[reason])
        raise Deferred(reasons.get(reason, f"平台未接收，状态码 {status}"))
    if (
        status not in {200, 201}
        or reply.get("payment_url")
        or reply.get("checkout_url")
    ):
        raise ResponseError()
    return reply


def schedule(item):
    reply = uneed_step("/launches", {"toolId": item, "tier": "free"})
    if (
        reply.get("scheduled") is not True
        or reply.get("paid") is not False
        or reply.get("premium") is not False
    ):
        raise ResponseError()
    return str(date.fromisoformat(reply["date"][:10]))
