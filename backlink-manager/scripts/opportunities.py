"""Read-only discovery, plus opt-in local tracking of relevant curated lists."""

from __future__ import annotations

import csv
import hashlib
from collections import Counter

from library import BASE, FREE, catalog, patch_platform, read_json
from packet import SAMPLES
from launch import boards


TOPIC_COLUMNS = dict(
    name="仓库",
    kind="主题",
    tags="相关关键词",
    method="参与线索",
    fit="先核实",
    source="项目说明或指南",
    line="说明文件行号（快照）",
    sample="说明中出现的站外网址",
    stars="收藏数",
    forks="派生数",
    pushed="最近推送",
    origin="元数据来源",
    snapshot="说明快照日",
    checked="本地筛选日",
)
SCREEN_COLUMNS = dict(
    number="序号",
    domain="候选域名",
    status="本轮筛选",
    http="首次访问状态或异常",
    checked="检查日",
    readable="有可读且通过初筛的页面",
    source="发现来源",
    code="平台编号",
    entry="已列入口",
    rule="官方说明",
    sample="第三方样本页",
    target="样本目标域名",
    access="表单线索",
)


def table(name):
    path = BASE / "references" / (name + ".tsv")
    with path.open(encoding="utf8") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def available(scope):
    if scope in ("topics", "screening"):
        return table(scope)
    evidence = read_json(SAMPLES, {})
    from channels import shortlist

    channels = boards()
    current = catalog()
    shared = shortlist(current)
    return [
        dict(
            row,
            sample={
                **evidence.get(code, {}),
                **{
                    k: v
                    for k, v in shared.get(code, {}).items()
                    if k
                    in {
                        "quality",
                        "score",
                        "verification",
                        "reciprocal",
                        "price",
                        "observed",
                        "target",
                        "sample",
                        "live",
                        "lost",
                        "login",
                        "automation",
                    }
                },
            },
            automation=channels[code]["access"]
            if code in channels
            and shared.get(code, {}).get("auto")
            and channels[code]["access"]
            in ("免登录直投", "已有授权可排期", "免登录送审")
            else "需现场核对",
        )
        for code, row in current.items()
        if row["mode"] in FREE
    ]


def discover(scope, keyword="", group="", limit=15, offset=0):
    if not 1 <= limit <= 100 or offset < 0:
        raise ValueError("每页显示 1 到 100 条，起始行不能为负数")
    rows = available(scope)
    terms = keyword.casefold().split()
    subset = []
    for row in rows:
        if group and group not in (
            row.get("kind"),
            row.get("automation"),
            row.get("method"),
            row.get("status"),
        ):
            continue
        values = (
            [v for k, v in row.items() if k not in ("source", "sample", "url")]
            if scope == "topics"
            else row.values()
        )
        text = " ".join(str(v) for v in values).casefold()
        if all(word in text for word in terms):
            subset.append(row)
    return dict(
        scope=scope,
        total=len(rows),
        matched=len(subset),
        groups=Counter(r.get("kind") or r.get("status") for r in rows),
        records=subset[offset : offset + limit],
    )


def track_topic(name):
    """Add one local specialist channel without authorizing any network action."""
    row = next(
        (t for t in table("topics") if t["name"].casefold() == name.casefold()), None
    )
    if not row:
        raise ValueError("请输入专题表内完整的组织名/仓库名")
    repo = row["name"]
    code = "topic-" + hashlib.sha256(repo.lower().encode()).hexdigest()[:16]
    existing = catalog().get(code)
    if existing:
        if existing["name"] != repo:
            raise ValueError("已有编号的仓库名不匹配")
        return existing
    channel = dict(
        id=code,
        name=repo,
        kind="专题投稿",
        mode="专项人工",
        fit=row["kind"] + " · " + row["fit"],
        requirements="先核对贡献规则、已收录条目、原创内容与主题的直接关系",
        notes=row["method"]
        + "，须维护者接受。仅在公开合集内出现实际官网网址才计入外链。",
        link="待实测",
        url="https://github.com/" + repo + "/pulls",
        source=row["source"],
        checked=row["checked"],
    )
    return patch_platform(channel)[code]
