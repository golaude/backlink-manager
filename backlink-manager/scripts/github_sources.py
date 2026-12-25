"""Read public directory data as text. Never execute repository content."""

from __future__ import annotations
import csv
import io
import json
import re
from http.client import HTTPSConnection
from channel_rules import safe_url, clean_text
from library import domain

SOURCES = {
    "alvinunreal": "awesome-submitlist/data/destinations.json",
    "foodpm": "seo-backlink-directory/README.md",
    "prajwal89": "awesome-directories-list/data/directories.csv",
    "volodstaimi": "Startup-Launch-List/data/directories.csv",
    "awesome-directories": "awesome-directories/supabase/seeds/directories.json",
    "maxlibin": "free-directory-submissions/README.md",
    "paulboguta": "awesome-dofollow-backlink-directories/README.md",
    "refined-so": "awesome-backlinks/README.md",
    "imsankz": "backlinkflow/data/directories.yaml",
}
CATEGORIES = {
    "directory": "工具目录",
    "marketplace": "应用市场",
    "citation": "企业资料",
    "community": "社区",
    "newsletter": "资讯投稿",
    "product-launch-site": "新品发布",
    "github": "GitHub 专题",
    "subreddit": "Reddit 版块",
    "ai": "人工智能",
    "startup": "创业项目",
    "general": "综合目录",
    "travel": "旅游",
    "linkinbio": "个人主页",
    "coupon": "优惠信息",
}


def source(owner):
    repo, path = SOURCES[owner].split("/", 1)
    return f"https://github.com/{owner}/{repo}/blob/HEAD/{path}"


def download(owner):
    repo, path = SOURCES[owner].split("/", 1)
    http = HTTPSConnection("raw.githubusercontent.com", timeout=22)
    try:
        http.request(
            "GET",
            f"/{owner}/{repo}/HEAD/{path}",
            headers={"User-Agent": "ChannelCatalog/1.0"},
        )
        response = http.getresponse()
        if response.status != 200:
            raise ValueError("获取失败 " + str(response.status))
        content = response.read(12_000_001)
        if len(content) > 12_000_000:
            raise ValueError("文件超出采集大小限制")
        return content.decode("utf-8-sig")
    finally:
        http.close()


def kind_of(category):
    key = category.lower().replace("-zh", "")
    if key in CATEGORIES:
        return CATEGORIES[key]
    for word, kind in [
        ("ai ", "人工智能"),
        ("startup", "创业项目"),
        ("review", "软件评测"),
        ("design", "设计展示"),
        ("launch", "新品发布"),
        ("software", "商业软件"),
        ("community", "社区"),
        ("press", "媒体投稿"),
        ("marketplace", "应用市场"),
    ]:
        if word in key:
            return kind
    return "综合目录"


def markdown(owner, raw):
    group = ""
    for line in raw.splitlines():
        if line.startswith("## "):
            group = line
        pairs = re.findall(r"\[([^\]]*)\]\((https?://[^)\s]+)\)", line)
        parts = [t.strip() for t in line.strip("|").split("|")]
        if (
            owner == "foodpm"
            and line.startswith("|")
            and pairs
            and "linkpad" not in line.lower()
        ):
            yield parts[0], pairs[-1][1], group, "", ""
        if owner == "maxlibin" and line.startswith("|") and len(parts) == 4:
            if parts[0].isdigit() and parts[2].startswith("http"):
                yield (
                    parts[1],
                    parts[2],
                    "directory",
                    "free" if "no badge" in group else "",
                    "",
                )
            elif pairs:
                yield parts[0], pairs[0][1], parts[1], "", ""
        if (
            owner == "paulboguta"
            and line.startswith("- **[")
            and pairs
            and "dofollow" in line.lower()
        ):
            yield (
                *pairs[0],
                "directory",
                (
                    "free"
                    if "free" in line.lower()
                    else "paid"
                    if "paid" in line.lower()
                    else ""
                ),
                "dofollow",
            )
        if owner == "refined-so" and line.startswith("- [") and pairs:
            yield *pairs[0], "directory", "", ""


def entries(owner, raw):
    if owner == "alvinunreal":
        for x in json.loads(raw)["destinations"]:
            yield (
                x["name"],
                x.get("submission_url") or x["website_url"],
                x["type"],
                x["pricing"],
                x["link_type"],
            )
    elif owner == "awesome-directories":
        for x in json.loads(raw):
            if x.get("is_active"):
                yield (
                    x["name"],
                    x.get("submission_url") or x["url"],
                    x["categories"][0] if x.get("categories") else "",
                    x["pricing_type"],
                    "",
                )
    elif owner in {"prajwal89", "volodstaimi"}:
        for x in csv.DictReader(io.StringIO(raw)):
            yield (
                x["name"],
                x.get("submit_url") or x["url"],
                x["category"],
                x["pricing"],
                x.get("link_type", ""),
            )
    elif owner == "imsankz":
        group = ""
        for line in raw.splitlines():
            if re.fullmatch(r"[\w-]+:", line):
                group = line[:-1]
            elif line.startswith("- name: "):
                name = line[8:].strip("'\"")
            elif line.startswith("  submitUrl: "):
                yield name, line[13:].strip("'\""), group, "", ""
    else:
        yield from markdown(owner, raw)


def parse(owner, raw):
    for name, url, category, price, link in entries(owner, raw):
        try:
            url = safe_url(url)
            name = clean_text(name, 180)
            if not name or not url:
                continue
        except (ValueError, TypeError):
            continue
        host = domain(url)
        service = host in {
            "github.com",
            "reddit.com",
            "old.reddit.com",
        } or category in {"github", "subreddit", "reddit", "awesome"}
        yield dict(
            owner=owner,
            name=name,
            url=url,
            domain=host,
            kind=kind_of(category),
            cost_hint=(price or "").lower(),
            link_hint=(link or "").lower(),
            category="专题" if service else "独立站",
            source=source(owner),
        )


def candidates(rows):
    result = []
    for r in rows:
        if re.search(
            r"(?i)(?:^|\.)(?:google\.com|discord\.gg|discord\.com|youtube\.com|github\.com|reddit\.com|tally\.so|typeform\.com|youtu\.be|notion\.site|forms\.gle)$|\.(?:sq|cor|gov)$|^(?:help|docs|learn)\.",
            r["domain"],
        ):
            continue
        if r["category"] != "独立站" or re.search(
            r"(?i)(adult|casino|gambl|xxx|porn|escort|slots?|betting|sexchat|hentai|nude|^t\.me$|^wa\.me$|^forms\.gle$|^docs\.google\.com$|^bit\.ly$|^x\.com$|^facebook\.com$|^twitter\.com$)",
            r["domain"],
        ):
            continue
        note = f"仓库线索，费用 {r['cost_hint'] or '未知'}，链接 {r['link_hint'] or '未知'}，以官网复核为准"
        result.append(
            dict(
                name=r["name"],
                url=r["url"],
                origin=r["source"],
                kind=r["kind"],
                notes=note,
            )
        )
    return result


def export_collection(rows):
    from reports import export_csv
    from library import ROOT, write_file

    headings = dict(
        owner="仓库作者",
        name="名称",
        url="原始地址",
        domain="域名",
        kind="类型",
        cost_hint="费用线索",
        link_hint="链接线索",
        category="来源分类",
        source="原始来源",
    )
    write_file(ROOT / "GitHub目录采集.csv", export_csv(headings, rows))


def mine(owners):
    from channels import add
    from library import BASE, ROOT, save_json, read_json
    from datetime import date
    import logging

    owners = list(dict.fromkeys(owners or SOURCES))
    if set(owners) - set(SOURCES):
        raise ValueError("可选仓库作者为 " + ", ".join(SOURCES))
    log = logging.getLogger("GitHubDirectories")
    archive = ROOT / "github-imports.json"
    with (BASE / "references/collections.tsv").open(encoding="utf8") as source_file:
        seed = list(csv.DictReader(source_file, delimiter="\t"))
    current = read_json(archive, {})
    results = {}
    for owner in owners:
        try:
            rows = list(parse(owner, download(owner)))
            if not rows:
                raise ValueError("未读到可用记录")
            leads = candidates(rows)
            saved = add(leads) if leads else {"created": 0}
            current[owner] = dict(date=str(date.today()), rows=rows)
            save_json(archive, current)
            results[owner] = dict(
                records=len(rows),
                candidates=len(leads),
                created=saved["created"],
                source=source(owner),
            )
        except Exception as error:
            log.exception("source=%s error_type=%s", owner, type(error).__name__)
            results[owner] = dict(error=type(error).__name__, source=source(owner))
    output = [r for r in seed if r["owner"] not in current]
    for item in current.values():
        output.extend(item["rows"])
    export_collection(output)
    return dict(results=results, records=len(output))
