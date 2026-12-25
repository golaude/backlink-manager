"""Free submission queues with a separate public-listing check."""

from __future__ import annotations

import os
import re
import time
from urllib.parse import urlencode, urlsplit

import launch_clients as api
from library import domain

QUEUES = {"postlaunchkit", "launchsignal", "neuronfeed"}
POST_CATEGORIES = frozenset(
    "ai-agents developer design-media productivity business finance games education health utilities".split()
)
SIGNAL_CATEGORIES = {
    "SaaS",
    "AI",
    "Developer Tools",
    "Design",
    "Marketing",
    "Productivity",
    "Other",
}


def contact(code, url):
    prefix = code.upper()
    email = os.getenv(prefix + "_CONTACT_EMAIL", "").strip()
    if (
        os.getenv(prefix + "_CONFIRMED_URL") != url
        or len(email) > 254
        or not re.fullmatch(r"[^\s@<>]+@[a-zA-Z0-9.-]+\.[A-Za-z]{2,}", email)
    ):
        raise api.Deferred("需要本项目获准用于该站投稿的联系邮箱和对应网址")
    return email


def text_field(fields, name, maximum, minimum=1):
    value = fields.get(name)
    if not isinstance(value, str) or not minimum <= len(value.strip()) <= maximum:
        raise api.Deferred(f"请核实 {name}，长度为 {minimum} 至 {maximum} 字符")
    return value.strip()


def prepare(code, url, fields):
    url = api.public_url(url)
    if urlsplit(url).query:
        raise api.Deferred("只用不含参数的正式产品网址")
    if code == "postlaunchkit":
        if fields.get("category") not in POST_CATEGORIES:
            raise api.Deferred("请填写 PostLaunchKit 的产品分类编号")
        return dict(
            name=text_field(fields, "name", 100),
            url=url,
            category=fields["category"],
            one_liner=text_field(fields, "tagline", 240),
            why_try=text_field(fields, "why_try", 500),
            agent_name="Codex",
        )
    contact(code, url)
    if code == "launchsignal":
        if fields.get("category") not in SIGNAL_CATEGORIES:
            raise api.Deferred("请填写 LaunchSignal 的正式产品分类")
        return dict(
            name=text_field(fields, "name", 120),
            url=url,
            description=text_field(fields, "description", 2000),
            category=fields["category"],
        )
    if code != "neuronfeed" or fields.get("ai_startup") != "yes":
        raise api.Deferred("仅适合确认从事人工智能业务的创业公司")
    return dict(
        name=text_field(fields, "name", 100, 2),
        website=url,
        tagline=text_field(fields, "tagline", 160, 5),
        description=text_field(fields, "description", 2000, 50),
    )


def public_result(code, slug, row, url):
    slug = api.handle(slug)
    if row.get("slug") != slug:
        raise api.ResponseError()
    if code == "launchsignal" and row.get("status") != "approved":
        raise api.Deferred("尚未确认上线，保留送审记录")
    target = row["website"] if code == "neuronfeed" else row["url"]
    if api.identity(target) != api.identity(url):
        raise api.Deferred("同域下已有不同路径，暂缓投递并检查归属")
    page = {
        "postlaunchkit": f"https://postlaunchkit.com/directory/{slug}/",
        "launchsignal": f"https://launchsignal.ai/l/{slug}",
        "neuronfeed": f"https://neuronfeed.com/startups/{slug}",
    }[code]
    return dict(result=page, handle=slug)


def project_search(url, name):
    # This index searches the product title and text, not the full domain name.
    label = domain(url).split(".")[0]
    queries = dict.fromkeys(value.casefold() for value in (name, label) if value)
    incomplete = False
    for query in queries:
        for page in range(1, 6):
            params = {"q": query}
            if page != 1:
                params["page"] = page
            result = api.get("postlaunchkit", "/projects?" + urlencode(params))
            yield result["results"]
            if not result.get("next"):
                break
        else:
            incomplete = True
    if incomplete:
        raise api.Deferred("相近项目太多，查重未完成，暂缓投递")


def read_batches(code, url, name=None):
    if code == "postlaunchkit":
        yield from project_search(url, name)
        return
    if code == "launchsignal":
        result = api.get(code, "/products?limit=100")
        if result.get("ok") is not True:
            raise api.ResponseError()
        yield result["products"]
        return
    offset = 0
    while offset < 10000:
        result = api.get(
            code, "/v1/startups?" + urlencode({"limit": 100, "offset": offset})
        )
        info = result["pagination"]
        items = result["data"]
        if info["offset"] != offset or type(info["has_more"]) is not bool:
            raise api.ResponseError()
        yield items
        if not info["has_more"]:
            return
        if not items or offset + len(items) >= info["total"]:
            raise api.ResponseError()
        offset += len(items)
        time.sleep(1.1)
    raise api.Deferred("目录过大，查重未完成，暂缓投递")


def search(code, url, name=None):
    for rows in read_batches(code, url, name):
        if not isinstance(rows, list):
            raise api.ResponseError()
        for row in rows:
            target = row.get("website" if code == "neuronfeed" else "url")
            if target and domain(target) == domain(url):
                return public_result(code, row["slug"], row, url)
    return {}


def preflight(code, body, url):
    if code == "postlaunchkit":
        options = api.get(code, "/categories")["results"]
        if body["category"] not in {row["slug"] for row in options}:
            raise api.Deferred("目录分类已变化，先复核")
    result = search(code, url, body["name"])
    if code == "launchsignal" and not result:
        return dict(
            coverage="仅查最近100个公开产品。平台提交时按域名查重，待审或已拒项目不会重复投递"
        )
    return result


def submit(code, public):
    body = public.copy()
    if code == "launchsignal":
        body["email"] = contact(code, body["url"])
    elif code == "neuronfeed":
        body["contactEmail"] = contact(code, body["website"])
    allowed = {
        "launchsignal": {"name", "url", "description", "category", "email"},
        "neuronfeed": {"name", "website", "tagline", "description", "contactEmail"},
        "postlaunchkit": {
            "name",
            "url",
            "one_liner",
            "why_try",
            "category",
            "agent_name",
        },
    }
    if set(body) != allowed[code]:
        raise api.Deferred("投稿字段与免费接口不符")
    status, result = api.request(code, api.PATHS[code], body)
    if status == 409:
        raise api.Deferred("平台报告重复、已有申请或已拒绝，勿重投")
    if status in {400, 401, 402, 403, 422, 429}:
        raise api.Deferred(f"平台未接收，状态码 {status}，停止本次投递")
    if result.get("checkout_url") or result.get("payment_url") or result.get("error"):
        raise api.ResponseError()
    if (
        code == "launchsignal"
        and status == 201
        and result.get("ok") is True
        and result.get("status") == "pending"
    ):
        return {"handle": api.handle(result["slug"])}
    if (
        code == "postlaunchkit"
        and status == 202
        and result.get("status") == "pending_review"
    ):
        return {"queue_id": api.handle(result["id"])}
    if (
        code == "neuronfeed"
        and status == 200
        and isinstance(result.get("message"), str)
        and result["message"].strip()
    ):
        return {}
    raise api.ResponseError()


def inspect_queue(code, previous, url, name=None):
    """Keep queue identifiers distinct from approved public page identifiers."""
    slug = previous.get("handle")
    if code == "postlaunchkit" and not slug and previous.get("queue_id"):
        reply = api.get(code, "/submissions/" + api.handle(previous["queue_id"]))
        state = reply["status"]
        if state in {"changes_requested", "rejected", "withdrawn"}:
            return dict(review_state=state)
        if state != "approved":
            raise api.Deferred("仍在审核或未确认结果，保留回执")
        match = re.fullmatch(
            r"https://postlaunchkit\.com/directory/([A-Za-z0-9_-]+)/?",
            reply["page_url"],
        )
        if not match:
            raise api.ResponseError()
        slug = match[1]
    if not slug or code == "neuronfeed":
        return search(code, url, name)
    slug = api.handle(slug)
    if code == "launchsignal":
        status, reply = api.request(code, "/products/" + slug)
        if status == 404:
            raise api.Deferred("仍未查到公开产品，保留回执，不重投")
        if status != 200 or reply.get("ok") is not True:
            raise api.ResponseError()
        row = reply["product"]
    else:
        row = api.get(code, "/projects/" + slug)
    return public_result(code, slug, row, url)
