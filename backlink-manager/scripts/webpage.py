#!/usr/bin/env python3
"""Read a public website in a clean browser. Never log in, fill or submit forms."""

from __future__ import annotations

import argparse
import ipaddress
import json
import os
import socket
import sys
from datetime import datetime
from functools import lru_cache
from urllib.parse import urljoin, urlsplit

from backlinks import setup_log
from library import (
    ROOT,
    SITES,
    checked_url,
    domain,
    same_project_path,
    save_json,
    site_key,
)

EXTRACT = """() => {
 const tags = ['description','og:title','og:description','og:image','og:url','og:site_name','og:type','robots','twitter:image']
 const meta = Object.fromEntries(tags.map(k => [k, document.querySelector('meta[property="'+k+'"],meta[name="'+k+'"]')?.content]).filter(x=>x[1]))
 const visible = el => el.getClientRects().length && getComputedStyle(el).visibility !== 'hidden' && getComputedStyle(el).opacity !== '0'
 const links = [...document.links].filter(a=>visible(a) && /^https?:/.test(a.href)).map(a=>({
   url:a.href, text:(a.innerText||a.getAttribute('aria-label')||a.querySelector('img')?.alt||'').trim().slice(0,120),
   rel:a.getAttribute('rel')||''
 }))
 const fields = [...document.querySelectorAll('input:not([type=hidden]),textarea,select')].filter(visible).slice(0,45).map(a=>({
   label:(a.labels?.[0]?.innerText||a.getAttribute('aria-label')||a.name||a.placeholder||'').trim().slice(0,110),
   type:a.type, required:a.required, max:a.maxLength>0?a.maxLength:undefined, accept:a.accept||undefined
 }))
 const logo = [...document.images].filter(a=>/logo|wordmark/i.test(a.alt+' '+a.src)&&visible(a)).map(a=>a.currentSrc)
 const icons = [...document.querySelectorAll('link[rel*=icon]')].map(a=>a.href)
 return {title:document.title, meta, canonical:document.querySelector('link[rel=canonical]')?.href,
    links, fields, logo, icons, text:document.body.innerText.slice(0,8500)}
}"""


@lru_cache(maxsize=256)
def public_host(host):
    # Local DNS proxies can map public domains to a synthetic 198.18.0.0/15 address.
    if (
        host.endswith((".internal", ".localhost", ".local", ".lan", ".home", ".localdomain"))
        or not host[-1].isalpha()
    ):
        return False
    try:
        addresses = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
        resolved = [ipaddress.ip_address(addr[4][0]) for addr in addresses]
        synthetic = ipaddress.ip_network("198.18.0.0/15")
        return bool(resolved) and all(ip.is_global or ip in synthetic for ip in resolved)
    except (OSError, ValueError):
        return False


def public_address(url):
    try:
        return public_host(urlsplit(checked_url(url)).hostname)
    except (ValueError, UnicodeError):
        return False


def allow_read(route):
    request = route.request
    if (
        request.method not in {"GET", "HEAD"}
        or request.resource_type == "media"
        or not public_address(request.url)
    ):
        route.abort()
    else:
        route.continue_()


def inspect_page(page, url):
    if not public_address(url):
        raise ValueError("仅支持可解析的公开网址")
    response = page.goto(url, wait_until="domcontentloaded", timeout=28000)
    if not response or not response.ok:
        raise ValueError(f"网页不可读取，HTTP {response.status if response else '未知'}")
    page.wait_for_timeout(1250)
    result = page.evaluate(EXTRACT)
    result.update(
        source=url,
        final=checked_url(page.url),
        captured=datetime.now().astimezone().isoformat(),
        robots_header=response.headers.get("x-robots-tag", ""),
    )
    return result


def media_file(page, url, directory, label):
    if not public_address(url) or urlsplit(url).query:
        return None
    try:
        response = page.request.get(url, timeout=7000, max_redirects=0)
        content_type = response.headers.get("content-type", "").split(";")[0].strip()
        extension = {
            "image/png": "png",
            "image/webp": "webp",
            "image/jpeg": "jpg",
            "image/x-icon": "ico",
            "image/vnd.microsoft.icon": "ico",
            "image/avif": "avif",
        }.get(content_type)
        if response.ok and extension and 0 < len(response.body()) <= 10_000_000:
            path = directory / f"{label}.{extension}"
            path.write_bytes(response.body())
            return str(path)
    except Exception as error:
        return "获取失败 " + type(error).__name__
    return None


def logo_capture(page, directory):
    # Some brands use inline SVG or a vector wordmark. Capture the actual element as rendered.
    logos = page.locator(
        'header svg[aria-label*="logo" i], header a[href="/"] svg, img[alt*="logo" i], img[src*="logo" i]'
    )
    for element in logos.all()[:5]:
        bounds = element.bounding_box(timeout=1500)
        if not bounds or min(bounds["width"], bounds["height"]) < 12 or bounds["y"] > 650:
            continue
        path = directory / "logo-preview.png"
        element.screenshot(path=str(path), animations="disabled", timeout=4000)
        return str(path)
    return None


def capture_assets(page, result, directory):
    assets = {}
    for label, sources in (
        ("logo", result["logo"]),
        ("icon", result.pop("icons")),
        ("share", [result["meta"].get("og:image", "")]),
    ):
        absolute = (urljoin(result["final"], url) for url in sources if url)
        urls = [u for u in absolute if u.startswith(("https://", "http://")) and not urlsplit(u).query]
        result[label] = urls[:4]
        if urls:
            assets[label] = media_file(page, urls[0], directory, label)
    if not assets.get("logo") or assets["logo"].startswith("获取失败"):
        try:
            assets["logo_preview"] = logo_capture(page, directory)
        except Exception as error:
            assets["logo_preview"] = "预览失败 " + type(error).__name__
        finally:
            page.evaluate("window.scrollTo(0,0)")
    return assets


def capture(page, result, key):
    project = site_key(result["final"], key)
    directory = SITES / project / "captures" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    directory.mkdir(parents=True, exist_ok=False)
    result["directory"] = str(directory)
    links = result.pop("links")
    result["internal"] = list(
        dict.fromkeys(
            a["url"]
            for a in links
            if a["url"].split("?")[0]
            and not urlsplit(a["url"]).query
            and urlsplit(a["url"]).hostname in {domain(result["final"]), "www." + domain(result["final"])}
        )
    )[:40]
    result["assets"] = capture_assets(page, result, directory)
    for name, width, height in [("desktop", 1600, 900), ("mobile", 390, 844)]:
        page.set_viewport_size(dict(width=width, height=height))
        page.wait_for_timeout(400)
        output = directory / (name + ".png")
        page.screenshot(path=str(output), animations="disabled", timeout=10000)
        result["assets"][name] = str(output)
    save_json(directory / "source.json", result)
    return result


def matches(result, target, project_key):
    found = []
    for anchor in result["links"]:
        try:
            if domain(anchor["url"]) == domain(target) and (
                not project_key or same_project_path(target, anchor["url"])
            ):
                found.append(anchor)
        except ValueError:
            continue
    return dict(
        page=result["final"],
        title=result["title"],
        captured=result["captured"],
        robots=result["meta"].get("robots", ""),
        robots_header=result["robots_header"],
        matches=found,
        conclusion="请核对链接位置和项目身份" if found else "未发现直链，检查跳转按钮、动态内容或登录要求",
    )


def read(args):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        context = browser.new_context(
            viewport={"width": 1600, "height": 900},
            accept_downloads=False,
            service_workers="block",
            locale="en-US",
        )
        context.route("**/*", allow_read)
        page = context.new_page()
        result = inspect_page(page, checked_url(args.url))
        if args.action == "capture":
            output = capture(page, result, args.key)
        elif args.action == "check":
            output = matches(result, checked_url(args.target), args.key)
        else:
            output = {k: result[k] for k in ("final", "title", "text", "fields", "meta", "robots_header")}
        browser.close()
        return output


def main():
    parser = argparse.ArgumentParser(
        description="公开网页取材、读表单或核验外链。需要 Playwright 和 Chromium"
    )
    parser.add_argument("action", choices=["capture", "inspect", "check"])
    parser.add_argument("url")
    parser.add_argument("--target", help="预期被链接的网站")
    parser.add_argument("--key")
    args = parser.parse_args()
    if args.action == "check" and not args.target:
        parser.error("check 需要 --target")
    os.umask(0o077)
    ROOT.mkdir(parents=True, exist_ok=True)
    logger = setup_log()
    try:
        result = read(args)
        logger.info("action=%s site=%s", args.action, domain(args.url))
        json.dump(result, sys.stdout, ensure_ascii=False, indent=2)
        sys.stdout.write("\n")
    except Exception as error:
        logger.exception("action=%s error_type=%s", args.action, type(error).__name__)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
