"""Validate project HTTP inputs before accessing the project store."""

import re
from urllib.parse import urlsplit

from channel_rules import clean_text, safe_url
from library import FIELDS, LISTS, site_key


def project_id(value):
    if (
        not isinstance(value, str)
        or not re.fullmatch(
            r"[a-z0-9][a-z0-9.-]*\.[a-z0-9-]+(?:__[a-z0-9][a-z0-9-]{0,63})?", value
        )
        or ".." in value
        or len(value) > 255
    ):
        raise ValueError("项目编号格式错误")
    return value


def _check_texts(value, depth=0):
    if depth > 6:
        raise ValueError("项目资料层级过多")
    if isinstance(value, dict):
        for key, item in value.items():
            clean_text(key, 160)
            _check_texts(item, depth + 1)
    elif isinstance(value, list):
        for item in value:
            _check_texts(item, depth + 1)
    elif not clean_text(value, 12000):
        raise ValueError("项目资料不能含空值")


def _profile(value):
    if not isinstance(value, dict) or set(value) - set(FIELDS) - {
        "recommend",
        "per_platform",
    }:
        raise ValueError("请按项目资料模板填写 profile")
    if not isinstance(value.get("recommend"), dict) or not isinstance(
        value.get("per_platform", {}), dict
    ):
        raise ValueError("请提供 recommend 对象，暂无推荐时使用空对象")
    for key in FIELDS:
        if not isinstance(value.get(key), list if key in LISTS else str):
            raise ValueError("请检查项目资料字段 " + key)
    _check_texts(value)
    return value


def creation(body):
    if not isinstance(body, dict) or set(body) - {"url", "name", "key", "profile"}:
        raise ValueError("仅支持 url、name、key 和 profile 字段")
    url = safe_url(clean_text(body.get("url"), 2048))
    host = urlsplit(url).hostname
    if (
        any(
            not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
            for label in host.split(".")
        )
        or not host[-1].isalpha()
    ):
        raise ValueError("请填写公开网站域名")
    key = body.get("key")
    if "key" in body and (not isinstance(key, str) or not key):
        raise ValueError("请检查项目别名 key")
    site = project_id(site_key(url, key))
    profile = _profile(body["profile"]) if "profile" in body else None
    name = clean_text(body.get("name", ""), 120)
    if profile is not None:
        title = clean_text(profile["name"], 120)
        if name and name != title:
            raise ValueError("项目名称与 profile.name 不一致")
        name = title
    if any(ord(char) < 32 for char in name):
        raise ValueError("项目名称需为单行文字")
    return dict(site=site, url=url, name=name, profile=profile)
