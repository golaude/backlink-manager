"""Separate observed restrictions, quality assessments and submission eligibility."""

from __future__ import annotations
from datetime import date
import ipaddress
import re
from urllib.parse import urlsplit, parse_qsl
from library import checked_url, domain

CHOICES = {
    "form": ["未知", "可见网址框", "无表单", "登录后可见"],
    "link_policy": ["未知", "免费普通直链", "免费受限", "需付费或反链", "无外链"],
    "stage": ["待核验", "部分核验", "已核验", "访问受阻", "暂停", "失效", "排除"],
    "price": ["未知", "免费", "有免费档", "需付费"],
    "reciprocal": ["未知", "无需", "可选", "必须"],
    "verification": [
        "未知",
        "无需",
        "人机验证",
        "本人操作",
        "邮箱验证",
        "手机验证",
        "域名验证",
    ],
    "login": ["未知", "无需", "需要", "有提示"],
    "email": ["未知", "无需", "需要"],
    "review": ["未知", "无需", "需要"],
    "automation": [
        "待核实",
        "免登录直投",
        "免登录送审",
        "授权后可投",
        "表单可自动",
        "需人工",
        "禁止自动",
    ],
    "quality": ["未知", "高", "中", "低"],
}
LABELS = dict(
    form="投稿表单",
    link_policy="免费档链接",
    portal="共享入口组",
    portal_url="共享提交页",
    sample_checked="样本复核日",
    name="平台名称",
    domain="域名",
    url="入口网址",
    kind="类型",
    stage="核验状态",
    price="费用",
    reciprocal="反链或徽章",
    verification="验证方式",
    login="登录",
    email="联系邮箱",
    review="编辑审核",
    automation="自动化",
    quality="质量",
    quality_reason="质量依据",
    checked="核验日期",
    source="规则或证据网址",
    fee_detail="收费细节",
    wait="审核时长",
    tags="标签",
    fit="适用范围",
    requirements="所需资料",
    notes="规则与操作要点",
    sample="公开样本页",
    target="样本指向域名",
    observed="样本链接属性",
    link="免费档链接说明",
    access="表单线索",
    board="榜单类型",
    origins="发现来源",
    aliases="其他入口",
    evidence="历史线索",
    updated="最近更新",
    id="编号",
    provisional="名称待核实",
    version="版本",
)
FIELDS = set(LABELS) - {
    "id",
    "domain",
    "provisional",
    "version",
    "origins",
    "aliases",
    "updated",
    "evidence",
    "board",
}
ADAPTERS = {"免登录直投", "免登录送审"}
MANUAL = {"需人工", "禁止自动"}
FREE_PRICES = {"免费", "有免费档"}
HOLD = {"暂停", "失效", "访问受阻", "排除"}
DEFAULT = {k: v[0] for k, v in CHOICES.items()}
WORD = re.compile(
    r"(?i)(?:bearer\s+\S+|-----BEGIN .*PRIVATE KEY|(?:secret|token|api_key|cookie|密码|验证码)\s*[=:：]\s*\S+|[\w.+-]+@[\w-]+\.[\w.-]+)"
)
PRESETS = {
    "all": "全部平台",
    "strict": "三条件优先",
    "free": "免费入口",
    "priority": "高质量免费",
    "auto": "可自动提交",
    "manual": "需要人工",
    "paid": "付费",
    "exchange": "必须反链",
    "pending": "待复核",
    "live": "已有外链",
}


def safe_url(value):
    url = checked_url(value)
    parsed = urlsplit(url)
    host = parsed.hostname
    if host.endswith((".local", ".localhost", ".internal", ".lan")) or any(
        re.search(
            "token|password|secret|auth|session|signature|email|^key$|^code$",
            name,
            re.I,
        )
        for name, _ in parse_qsl(parsed.query, keep_blank_values=True)
    ):
        raise ValueError("仅记录不含私人信息的公开网址")
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return url
    if not ip.is_global:
        raise ValueError("不能登记本地或内部地址")
    return url


def clean_text(value, limit=1800):
    if (
        not isinstance(value, str)
        or len(value) > limit
        or "\x00" in value
        or WORD.search(value)
    ):
        raise ValueError("检查字段长度与格式，不能保存个人邮箱、密钥或验证信息")
    return value.strip()


def validate(data):
    if not isinstance(data, dict) or not data or set(data) - FIELDS:
        raise ValueError("提交了未知字段或空更新，请查看字段说明")
    patch = {}
    for key, raw in data.items():
        value = clean_text(
            raw,
            1800
            if key
            in {
                "notes",
                "requirements",
                "source",
                "sample",
                "url",
                "fit",
                "quality_reason",
            }
            else 280,
        )
        if key in CHOICES and value not in CHOICES[key]:
            raise ValueError(f"{LABELS[key]}须选自 {CHOICES[key]}")
        if key in {"name", "kind", "url", "checked"} and not value:
            raise ValueError("名称、类型、日期和网址不能为空")
        if key in {"url", "sample", "source", "portal_url"} and value:
            value = safe_url(value)
        if key == "target" and value:
            value = domain(safe_url(value))
        if (
            key in {"checked", "sample_checked"}
            and value
            and date.fromisoformat(value) > date.today()
        ):
            raise ValueError("不能使用未来日期")
        patch[key] = value
    return patch


def normalize(row):
    return {**DEFAULT, **row}


def available(row):
    return (
        row["stage"] == "已核验"
        and row["price"] in FREE_PRICES
        and row["quality"] != "低"
        and row["reciprocal"] in {"无需", "可选"}
        and row.get("mode") != "专项人工"
        and row["automation"] != "禁止自动"
        and row["link_policy"] != "无外链"
        and row.get("domain") != "github.com"
        and row.get("stage") not in HOLD
        and bool(row.get("source") and row.get("checked"))
    )


def automated(row):
    return (
        available(row)
        and row["automation"] in ADAPTERS | {"表单可自动", "授权后可投"}
        and row["verification"] == "无需"
        and (row["login"] == "无需" or row["automation"] == "授权后可投")
    )


def needs_person(row):
    return row["automation"] in MANUAL or row["verification"] not in {"无需", "未知"}


def validate_review(old, patch, row):
    if row.get("portal") and not row.get("portal_url"):
        raise ValueError("指定共享入口组时也请给出该组的官方申请地址")
    if "url" in patch and domain(row["url"]) not in {old["domain"], domain(old["url"])}:
        raise ValueError("不能将已有编号改到其他平台，请登记新站")
    if old.get("checked", "") > row["checked"]:
        raise ValueError("新核验日期早于已有记录")
    if row["stage"] == "已核验" and (not row.get("source") or row["price"] == "未知"):
        raise ValueError("已核验需要提供证据网址和费用判断，不确定请选部分核验")
    if row["quality"] != "未知" and not row.get("quality_reason"):
        raise ValueError("质量评级需说明依据")
    if ("quality" in patch and row["quality"] == "高") and not row.get("source"):
        raise ValueError("高质量初评需可复核的来源")
    if "automation" in patch and patch["automation"] in ADAPTERS | {"授权后可投"}:
        from launch import boards

        if boards().get(old["id"], {}).get("access") != patch["automation"]:
            raise ValueError("只有已经实现对应提交接口的平台可使用此标记")
    if row["automation"] in ADAPTERS | {"表单可自动", "授权后可投"} and not automated(
        row
    ):
        if patch.get("automation") and patch["automation"] != old.get("automation"):
            raise ValueError("标记可自动投递前请核实费用、反链、验证和登录条件")
        row["automation"] = "需人工" if needs_person(row) else "待核实"
    if row.get("observed") and not row.get("sample") and "observed" in patch:
        raise ValueError("记录样本属性时请附公开页面")


def review(old, data):
    patch = validate(data)
    patch.setdefault("checked", date.today().isoformat())
    row = normalize({**old, **patch})
    if "name" in patch and patch["name"] != row["domain"]:
        row["provisional"] = False
    if "url" in patch and patch["url"] != old["url"]:
        row["aliases"] = sorted(
            (set(old.get("aliases", [])) | {old["url"]}) - {patch["url"]}
        )
    if any(
        k in patch and old.get(k) != row.get(k)
        for k in ["sample", "target", "observed"]
    ) and not patch.get("sample_checked"):
        row["sample_checked"] = ""
    if "url" in patch and row["url"] != old["url"]:
        if "form" not in patch:
            row["form"] = "未知"
        if "link_policy" not in patch:
            row["link_policy"] = "未知"
    validate_review(old, patch, row)
    return row


def triple(row):
    return bool(
        available(row)
        and row["form"] == "可见网址框"
        and row["link_policy"] == "免费普通直链"
        and row.get("observed") == "普通直链"
        and row.get("target")
        and row.get("sample")
        and row.get("sample_checked")
        and not re.search(
            r"nofollow|sponsored|ugc|不跟随", row.get("last_rel", ""), re.I
        )
        and domain(row["sample"]) in {row["domain"], domain(row["url"])}
        and domain(row["target"]) != row["domain"]
    )


def matches(row, preset):
    return {
        "all": True,
        "strict": triple(row),
        "free": available(row),
        "priority": available(row) and row["quality"] == "高",
        "auto": automated(row),
        "manual": needs_person(row),
        "paid": row["price"] == "需付费",
        "exchange": row["reciprocal"] == "必须",
        "pending": row["stage"] in {"待核验", "部分核验", "访问受阻"},
        "live": row["live"] > 0,
    }[preset]


def priority(row):
    points = 0
    reasons = []
    for condition, amount, reason in (
        (row["quality"] == "高", 40, "高质量初评"),
        (row["quality"] == "中", 15, "中等质量"),
        (row["live"] > 0, 35, "已有项目外链"),
        (bool(row.get("sample")), 10, "有公开样本"),
        (row.get("observed") == "普通直链", 10, "普通直链样本"),
        (automated(row), 8, "支持自动提交"),
        (bool(row["lost"]), -18, "曾失效"),
        (row["failed"] > 0, -8, "有失败或受阻记录"),
        (row.get("stale"), -10, "规则需复核"),
    ):
        if condition:
            points += amount
            reasons.append(reason)
    if triple(row):
        points += 10
        reasons.append("免费档普通直链与表单已核对")
    row["strict"] = triple(row)
    row["reasons"] = reasons
    row["score"] = max(0, points) if available(row) else 0
    row["eligible"] = available(row)
    row["auto"] = automated(row)
    return row
