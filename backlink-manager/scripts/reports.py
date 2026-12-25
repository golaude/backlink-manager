"""Produce human-readable local files from the ledger. No network calls."""

from __future__ import annotations

import csv
import io
import json
from collections import Counter
from datetime import date

from library import (
    BASE,
    FIELDS,
    domain,
    FREE,
    MODES,
    ROOT,
    SITES,
    STATES,
    plan,
    read_json,
    write_file,
)
from opportunities import table, TOPIC_COLUMNS, SCREEN_COLUMNS
from packet import SAMPLES
from launch import boards, board_progress


def clean(value):
    return " ".join(str(value).replace("|", "｜").splitlines())


def profile_markdown(record):
    kit = record["profile"]
    lines = [
        "# " + kit["name"],
        "",
        record["url"],
        "",
        "资料更新时间 " + record["updated"][:10],
    ]
    for field, label in FIELDS.items():
        value = kit[field]
        if isinstance(value, list):
            value = "\n".join("- " + v for v in value) or "暂无"
        if field in {"tagline_short", "tagline", "short", "medium", "long"}:
            label += f" · {len(value)} 字符"
        lines.extend(["", "## " + label, "", value])
    for code, draft in kit.get("per_platform", {}).items():
        lines.extend(["", "## " + code + " 专用资料", ""])
        for key, value in draft.get("fields", {}).items():
            value = "、".join(value) if isinstance(value, list) else value
            lines.append(f"- {key} · {value}")
        lines.extend("- 待补 · " + v for v in draft.get("missing", []))
    return "\n".join(lines) + "\n"


def catalog_markdown(platforms):
    samples = read_json(SAMPLES, {})
    lines = [
        "# 免费外链清单与核查记录",
        "",
        "[渠道达标进度](./渠道达标进度.md) · [新增候选核验](./新渠道核验.csv) · [免费平台表](./免费外链平台.csv) · [免登录接口](./免登录接口.csv) · [补充验证](./补充验证.csv) · [专题线索](./专题投稿.csv) · [核验方法和来源](./核验方法.md)",
        "",
        "[查看原批次逐项核验表](./渠道核验明细.csv) · [按类型、费用或核验结论筛选](./总览.html)",
        "",
        "前两组有免费入口。免费发布仍可能需要审核或选择日期。排队不保证收录。其余分组不自动入队。",
        "普通链接指页面未加限制标记的链接。nofollow 表示发布方提示搜索引擎不跟随。两者均不保证排名或流量。",
        "规则与样本分开记录。样本来自第三方，套餐未知，只代表当日观察。ugc 表示用户内容，sponsored 表示推广。跳转要检查最终落点。",
        "",
    ]
    for mode in MODES:
        entries = [row for row in platforms.values() if row["mode"] == mode]
        lines += [
            f"## {mode} · {len(entries)}",
            "",
            "| 平台入口 | 类型及适用范围 | 准备材料 | 关键要点 | 链接 | 规则核查日 |",
            "| --- | --- | --- | --- | --- | --- |",
        ]
        for item in entries:
            row = {k: clean(v) for k, v in item.items()}
            if row["id"] in samples:
                example = samples[row["id"]]
                row["link"] += f" · [样本 {example['observed']}]({example['page']})"
            lines.append(
                (
                    "| [{name}]({url}) | {kind} · {fit} | {requirements} | {notes} | {link} | "
                    "[{checked}]({source}) |"
                ).format(**row)
            )
        lines.append("")
    return "\n".join(lines)


def history_markdown(record, rows, platforms):
    lines = [
        "# " + record["site"] + " 外链进展",
        "",
        "每个平台只统计最近状态。下方保留操作历史。",
        "",
        "| 平台 | 当前进展 | 下次处理 | 发布日 | 到期日 | 结果页 | 依据或下一步 |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in rows:
        link = f"[{r['rel']}]({r['page']})" if r.get("page") else ""
        values = [
            r["platform"],
            r["state"],
            r.get("due", ""),
            r.get("scheduled", ""),
            r.get("expires", ""),
            link,
            r["note"],
        ]
        lines.append("| " + " | ".join(map(clean, values)) + " |")
    lines.extend(["", "## 操作历史", ""])
    for code, events in record["history"].items():
        lines.append("### " + platforms[code]["name"] + "\n")
        for event in events:
            values = [event["at"], STATES[event["status"]], event["note"]]
            values += [
                label + event[key]
                for key, label in (
                    ("scheduled", "排期 "),
                    ("due", "复查 "),
                    ("expires", "到期 "),
                    ("page", "公开页 "),
                    ("result", "榜单详情 "),
                    ("position", "名次 "),
                    ("target", "指向 "),
                    ("rel", "链接属性 "),
                )
                if key in event
            ]
            if "votes" in event:
                values.append(f"{event['votes']} 票")
            lines.append("- " + " · ".join(map(clean, values)))
        lines.append("")
    return "\n".join(lines) + "\n"


def spreadsheet_text(rows):
    headings = dict(
        site="项目",
        url="项目网址",
        platform="平台",
        kind="类型",
        mode="费用",
        entry="提交入口",
        state="状态",
        at="更新时间",
        due="下次处理",
        scheduled="排期",
        expires="到期",
        page="实际公开页",
        target="指向网址",
        rel="实测链接属性",
        note="依据或下一步",
    )
    return export_csv(headings, rows)


def export_csv(headings, rows):
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(headings.values())
    for row in rows:
        values = [clean(row.get(key, "")) for key in headings]
        writer.writerow(
            [
                "'" + value
                if value.lstrip().startswith(("=", "@", "+", "-"))
                else value
                for value in values
            ]
        )
    return "\ufeff" + output.getvalue()


def snapshot(platforms):
    sites, tasks, launches = [], [], []
    for path in sorted(SITES.glob("*/record.json")):
        record = read_json(path)
        rows = list(plan(record, platforms))
        launches.extend(board_progress(record, rows))
        counts = Counter(row["state"] for row in rows)
        sites.append(
            dict(
                site=record["site"],
                name=record.get("profile", {}).get("name") or record.get("name") or record["site"],
                counts=counts,
                url=record["url"],
                kit="profile" in record,
            )
        )
        for row in rows:
            platform = platforms[row["code"]]
            tasks.append(
                dict(
                    row,
                    site=record["site"],
                    url=record["url"],
                    kind=platform["kind"],
                    mode=platform["mode"],
                    entry=platform["url"],
                )
            )
        write_file(path.with_name("进度.md"), history_markdown(record, rows, platforms))
        if "profile" in record:
            write_file(path.with_name("资料.md"), profile_markdown(record))
    return sites, tasks, launches


def audit_rows():
    with (BASE / "references/candidate-audit.tsv").open(encoding="utf8") as source:
        return list(csv.DictReader(source, delimiter="\t"))


def query_audit(keyword="", status=None):
    reviews = audit_rows()
    counts = Counter(row["status"] for row in reviews)
    if status and status not in counts:
        raise ValueError("可选结论有 " + "、".join(counts))
    matches = [
        row
        for row in reviews
        if (not status or row["status"] == status)
        and keyword.casefold() in " ".join(row.values()).casefold()
    ]
    result = dict(total=len(reviews), by_status=counts, matched=len(matches))
    if keyword or status:
        result["records"] = matches
    return result


def audit_spreadsheet(rows):
    headings = dict(
        number="原序号",
        name="原平台",
        kind="原分类",
        status="核验结论",
        reason="依据与限制",
        checked="核验日期",
        source="核查页",
        entry="清单入口",
        code="平台编号",
        sample="第三方样本页",
        target="样本目标域名",
        observed="观察到的链接（样本套餐未知）",
        url="历史地址（仅存档）",
        http="首次访问状态及补查方式",
    )
    return export_csv(headings, rows)


def launch_spreadsheet(rows):
    headings = dict(
        site="项目",
        name="平台",
        kind="类型",
        access="操作条件",
        state="进度",
        scheduled="排期",
        due="复查日",
        result="平台结果",
        position="名次",
        votes="票数",
        observed="数据核查时间",
        page="实测外链页",
        rel="链接属性",
        note="依据或下一步",
        at="最近操作",
    )
    return export_csv(headings, rows)


def launch_markdown(available):
    lines = [
        "# 免费产品打榜与自动发布条件",
        "",
        "[查看打榜工作台](./总览.html#boards) · [导出项目进度](./打榜进度.csv)",
        "",
        "默认只操作匹配本产品的免费渠道。免登录平台也会查重和审核。名次只记录平台提供的数据，产品上线后另查公开外链。",
        "",
        "| 平台与官方说明 | 编号 | 榜单 | 自动发布条件 | 要点 | 核查日期 |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for board in available.values():
        lines.append(
            "| [{name}]({source}) | `{code}` | {kind} | {access} | {rule} | {checked} |".format(
                **board
            )
        )
    return "\n".join(lines) + "\n"


def channel_progress(records, data):
    """Count each publication site once, regardless of board and product count."""

    def key(row):
        return row.get("site_domain") or domain(row["url"])

    goal = 3000
    sites = {key(row) for row in records}
    samples = {key(row) for row in records if row.get("page") and row.get("target")}
    direct = {key(row) for row in records if row["automation"] == "免登录直投"}
    queues = {key(row) for row in records if row["automation"] == "免登录送审"}
    live_codes = {row["code"] for row in data["tasks"] if row["status"] == "live"}
    live = {key(row) for row in records if row["id"] in live_codes}
    auto = direct | queues
    return dict(
        goal=goal,
        free_sites=len(sites),
        samples=len(samples),
        direct=len(direct),
        review=len(queues),
        adapters=len(auto),
        live_sites=len(live),
        live_adapter_sites=len(live & auto),
        free_gap=max(goal - len(sites), 0),
        adapter_gap=max(goal - len(auto), 0),
    )


def progress_report(counts, data):
    status = Counter(item["status"] for item in data["screening"])
    lines = [
        "# 免费外链渠道进度",
        "",
        f"更新于 {data['generated']}。目标为 {counts['goal']:,} 家独立、免费、适合产品且可由 AI 完成投稿的平台。",
        "",
        "| 核对项 | 独立网站数 | 计数依据 |",
        "| --- | ---: | --- |",
        f"| [有免费入口](./免费外链平台.csv) | {counts['free_sites']:,} | 允许免费申请或排队，部分需账号或本人配合 |",
        f"| 有公开样本 | {counts['samples']:,} | 看到了其他产品的外链，无法据此确定其套餐 |",
        f"| [已接入免登录接口](./免登录接口.csv) | {counts['adapters']:,} | {counts['direct']} 家可直接提交，{counts['review']} 家由编辑决定是否刊登 |",
        f"| 项目已查到外链 | {counts['live_sites']:,} | 已核实公开页面链接到自己的产品，跨项目按平台去重 |",
        f"| 其中有免登录接口 | {counts['live_adapter_sites']:,} | 同一平台具备接口且存在项目外链记录，发布方式以历史记录为准 |",
        "",
        f"仅按免费入口计算，还差 **{counts['free_gap']:,}** 家。按已接入免登录接口计算，还差 **{counts['adapter_gap']:,}** 家。上表各行有重叠，不能相加。",
        "质量要结合产品受众、目录内容和实际引流判断。只读核验、模拟回执、提交待审和第三方样本均不产生项目实绩。",
        "",
        "## 候选筛查",
        "",
        f"[扩充候选](./新渠道核验.csv) 共 {len(data['screening']):,} 个主域名。[原 202 条](./渠道核验明细.csv) 独立存档。GitHub 专题不计入独立平台。",
        "",
        "| 筛查结果 | 域名数 |",
        "| --- | ---: |",
    ]
    for label, number in status.most_common():
        result = "累计新增免费入口" if label == "本次新增" else clean(label)
        lines.append(f"| {result} | {number:,} |")
    lines.extend(
        [
            "",
            "[核验方法与来源](./核验方法.md) · [查看总览](./总览.html) · [最新补充](./补充验证.csv) · [优先试投](./优先试投.csv)",
            "",
        ]
    )
    return "\n".join(lines)


def export_opportunities(data):
    contact = dict(
        id="编号",
        name="平台",
        kind="类型",
        mode="方式",
        fit="适用范围",
        requirements="所需资料",
        notes="要点",
        link="链接说明",
        url="提交入口",
        source="规则页",
        checked="核查日",
        automation="自动化条件",
        access="表单线索",
        page="第三方样本",
        target="样本目标",
        observed="样本链接属性",
    )
    domains = {
        r["code"]: r["domain"] for r in data["screening"] if r["code"] and r["entry"]
    }
    records = [
        dict(
            p,
            site_domain=domains.get(p["id"]),
            **{
                k: v
                for k, v in data["samples"].get(p["id"], {}).items()
                if k in ("access", "page", "target", "observed")
            },
        )
        for p in data["platforms"]
        if p["mode"] in FREE
    ]
    write_file(ROOT / "免费外链平台.csv", export_csv(contact, records))
    supplemental = [
        row
        for row in records
        if data["samples"].get(row["id"], {}).get("origin") == "二次复核"
    ]
    automatic = [
        row for row in records if row["automation"] in {"免登录直投", "免登录送审"}
    ]
    automatic.sort(key=lambda row: (row["automation"] == "免登录送审", row["id"]))
    write_file(ROOT / "补充验证.csv", export_csv(contact, supplemental))
    write_file(ROOT / "免登录接口.csv", export_csv(contact, automatic))
    data["progress"] = channel_progress(records, data)
    write_file(ROOT / "渠道达标进度.md", progress_report(data["progress"], data))
    prioritized = [
        row
        for row in records
        if row.get("access") == "可见网址输入框"
        and row.get("observed") == "普通直链"
        and row.get("link_policy") not in {"免费受限", "需付费或反链", "无外链"}
    ]
    write_file(ROOT / "优先试投.csv", export_csv(contact, prioritized))
    write_file(ROOT / "新渠道核验.csv", export_csv(SCREEN_COLUMNS, data["screening"]))
    write_file(ROOT / "专题投稿.csv", export_csv(TOPIC_COLUMNS, data["topics"]))
    write_file(
        ROOT / "核验方法.md",
        (BASE / "references/sources.md").read_text(encoding="utf8"),
    )


def export_queues(rows, fields, cell):
    selected = [
        "id",
        "name",
        "url",
        "kind",
        "quality",
        "quality_reason",
        "price",
        "reciprocal",
        "form",
        "link_policy",
        "login",
        "verification",
        "automation",
        "source",
        "sample",
        "target",
        "observed",
        "sample_checked",
        "portal",
        "portal_url",
        "fit",
        "requirements",
        "notes",
        "last_note",
        "checked",
    ]
    headings = {"rank": "顺序", **{k: fields[k] for k in selected}}
    shortlist = [
        r
        for r in rows
        if r["eligible"]
        and r.get("observed") == "普通直链"
        and r["form"] == "可见网址框"
        and r["link_policy"] not in {"免费受限", "需付费或反链", "无外链"}
    ]
    for name, strict in [("三条件优先队列.csv", True), ("三条件待复核.csv", False)]:
        items = [r for r in shortlist if r["strict"] == strict]
        entries = [
            dict(rank=i, **{k: cell(row.get(k, "")) for k in selected})
            for i, row in enumerate(items, 1)
        ]
        write_file(ROOT / name, export_csv(headings, entries))


def registry_fields():
    from channel_rules import LABELS

    fields = dict(
        id="编号",
        name="名称",
        domain="域名",
        url="地址",
        kind="类型",
        score="优先分",
        eligible="可选免费",
        auto="可自动",
        **{
            k: v
            for k, v in LABELS.items()
            if k not in {"name", "domain", "url", "kind", "id"}
        },
    )
    fields.update(
        strict="符合三项",
        project_status="当前项目状态",
        handled_by="同入口已处理",
        live="有效项目数",
        pending="待核项目数",
        lost="失效项目数",
        failed="受阻或失败项目数",
        last_at="最近一次处理",
        last_status="最近状态",
        last_note="最近经验",
        last_page="最近核实页面",
        last_rel="实投链接属性",
        last_verified="最近核实外链",
        reasons="排序依据",
    )
    return fields


def registry_cell(v):
    if isinstance(v, list):
        return " · ".join(v)
    if isinstance(v, bool):
        return "是" if v else "否"
    return v


def registry_csv(rows):
    fields = registry_fields()
    return export_csv(
        fields,
        ({k: registry_cell(v) for k, v in r.items() if k in fields} for r in rows),
    )


def export_registry(data):
    from channels import all_rows

    rows = all_rows()
    rows.sort(key=lambda row: (not row["eligible"], -row["score"], row["domain"]))
    write_file(ROOT / "全部外链网站.csv", registry_csv(rows))
    export_queues(rows, registry_fields(), registry_cell)
    if not (ROOT / "GitHub目录采集.csv").exists():
        from github_sources import export_collection

        export_collection(table("collections"))
    lookup = {r["id"]: r for r in rows}
    for platform in data["platforms"]:
        code = platform["id"]
        row = lookup.get(code)
        if not row:
            continue
        platform["link_policy"] = row["link_policy"]
        if not row["auto"]:
            platform["automation"] = (
                row["automation"]
                if row["automation"] in {"禁止自动", "需人工"}
                else "需现场核对"
            )
        if row.get("sample"):
            sample = data["samples"].setdefault(code, {})
            sample.update(
                page=row["sample"],
                target=row.get("target", ""),
                observed=row.get("observed", ""),
                access=row.get("access", ""),
            )
    return dict(
        total=len(rows),
        strict=sum(r["strict"] for r in rows),
        priority=sum(r["eligible"] and r["quality"] == "高" for r in rows),
        automated=sum(r["auto"] for r in rows),
        free=sum(r["eligible"] for r in rows),
    )


def report(platforms):
    sites, tasks, launches = snapshot(platforms)
    available = boards()
    rows = []
    for code, board in available.items():
        matched = [r for r in launches if r["code"] == code]
        rows.extend(matched or [board])
    live = Counter(row["code"] for row in tasks if row["status"] == "live")
    data = dict(
        sites=sites,
        tasks=tasks,
        boards=rows,
        live=live,
        samples=read_json(SAMPLES, {}),
        platforms=[
            dict(
                p,
                automation=available[code]["access"]
                if code in available
                and available[code]["access"]
                in ("免登录直投", "已有授权可排期", "免登录送审")
                and p["mode"] in FREE
                else "需现场核对",
            )
            for code, p in platforms.items()
        ],
        candidates=audit_rows(),
        topics=table("topics"),
        screening=table("screening"),
        modes=MODES,
        states=STATES,
        generated=str(date.today()),
    )
    summary = export_registry(data)
    export_opportunities(data)
    template = (BASE / "assets/board.html").read_text(encoding="utf8")
    encoded = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    write_file(ROOT / "总览.html", template.replace("__LOCAL_DATA__", encoded))
    write_file(ROOT / "平台清单.md", catalog_markdown(platforms))
    write_file(ROOT / "外链进度.csv", spreadsheet_text(tasks))
    write_file(ROOT / "打榜进度.csv", launch_spreadsheet(launches))
    write_file(ROOT / "打榜平台.md", launch_markdown(available))
    write_file(ROOT / "渠道核验明细.csv", audit_spreadsheet(data["candidates"]))
    due = [task for task in tasks if task.get("due", "9999") <= data["generated"]]
    return dict(
        directory=str(ROOT),
        registry=summary,
        channel_progress=data["progress"],
        sites=sites,
        follow_up=due,
        free=sum(p["mode"] in FREE for p in platforms.values()),
        platforms=len(platforms),
        topic_leads=len(data["topics"]),
        screened_domains=len(data["screening"]),
        screening_by_status=Counter(t["status"] for t in data["screening"]),
        candidates=len(data["candidates"]),
        reviewed_by_status=Counter(r["status"] for r in data["candidates"]),
        live_by_platform=live,
        boards=len(available),
        no_login_review=[
            p["id"] for p in data["platforms"] if p["automation"] == "免登录送审"
        ],
        no_login_adapters=[
            p["id"] for p in data["platforms"] if p["automation"] == "免登录直投"
        ],
        launch_progress=launches,
    )
