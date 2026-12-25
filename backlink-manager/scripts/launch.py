"""Local planning, user-scoped free submissions, and receipt reconciliation."""

from __future__ import annotations

import csv
from datetime import date
import os

import launch_clients as api
import editorial
from library import BASE, FREE, add_event, latest, save_json
from packet import adapt, checks

BAD_RESPONSE = (
    api.ResponseError,
    KeyError,
    AttributeError,
    ValueError,
    TypeError,
    IndexError,
)


def boards():
    with (BASE / "references/boards.tsv").open(encoding="utf8") as stream:
        return {
            r["code"]: dict(r, checked="2026-12-21")
            for r in csv.DictReader(stream, delimiter="\t")
        }


def board_progress(record, rows):
    index = boards()
    result = []
    for row in rows:
        code = row["code"]
        if code not in index:
            continue
        item = dict(index[code], **row, site=record["site"])
        check = record.get("launch_checks", {}).get(code)
        if check and row["status"] == "ready":
            item.update(state="上次跳过", note=check["date"] + " · " + check["note"])
        result.append(item)
    return result


def plan_one(record, code, board, platforms, resume=False):
    kit = record["profile"]
    previous = latest(record, code)
    reason = kit["recommend"].get(code)
    row = dict(code=code, name=board["name"], access=board["access"], eligible=False)
    if code in platforms and (code in api.HOSTS or code == "producthunt"):
        local = kit["per_platform"].get(code, {})
        fields = adapt(kit, code, local)
        if code == "producthunt":
            fields["tags"] = fields["tags"][:3]
            row["draft"] = dict(website=record["url"], **fields)
            row["check"] = checks(code, fields)
            row["missing"] = local.get("missing", [])
    if resume:
        if not (
            code == "uneed"
            and previous.get("status") == "draft"
            and previous.get("resumable")
            and previous.get("tool_id")
            and previous.get("product_name") == kit["name"]
        ):
            return dict(row, note="无可安全恢复的同一产品草稿")
        row["resume_id"] = previous["tool_id"]
    elif previous and previous["status"] != "ready":
        return dict(row, note="已有进展，勿重复提交", receipt=previous)
    if code not in api.HOSTS or board["access"] not in {
        "免登录直投",
        "已有授权可排期",
        "免登录送审",
    }:
        return dict(row, note=board["rule"])
    if code not in platforms or platforms[code]["mode"] not in FREE:
        return dict(row, note="平台条件变化，需复核")
    from channels import adapter_allowed

    if not adapter_allowed(code):
        return dict(row, note="当前渠道条件不满足自动提交要求，请复核最新核验记录")
    from channels import shortlist

    group = shortlist([code]).get(code, {}).get("portal", "").casefold()
    if group and any(
        other != code
        and info.get("portal", "").casefold() == group
        and latest(record, other).get("status") not in {"ready", "skipped"}
        for other, info in shortlist(record["history"]).items()
    ):
        return dict(row, note="同一投稿入口已有其他平台记录，跳过")
    if not reason:
        return dict(row, note="未列入本项目推荐，跳过")
    if local.get("missing"):
        return dict(row, note="缺少专用资料", missing=local["missing"])
    try:
        create = editorial.prepare if code in editorial.QUEUES else api.payload
        row["payload"] = create(code, record["url"], fields)
    except (ValueError, api.Deferred) as exc:
        return dict(row, note=str(exc))
    if code == "uneed" and not (
        os.getenv("UNEED_ACCESS_TOKEN")
        and os.getenv("UNEED_CONFIRMED_NAME") == kit["name"]
        and os.getenv("UNEED_CONFIRMED_URL") == record["url"]
    ):
        return dict(row, note="缺少当前产品确认或有效会话，自动跳过")
    return dict(row, eligible=True, note=reason)


def event(record, path, platform, status, note, **facts):
    details = facts.pop("link_evidence", {})
    if "scheduled_date" in facts:
        details["scheduled"] = facts.pop("scheduled_date")
    if status == "live":
        details["due"] = latest(record, platform["id"]).get("due")
    item = add_event(record, platform, status, note, **details)
    if "result" in facts:
        for key in ("position", "votes"):
            if key not in facts:
                item.pop(key, None)
        item["observed"] = item["at"]
    item.update(facts)
    save_json(path, record)
    return item


def preflight(code, body, url):
    if code in editorial.QUEUES:
        return editorial.preflight(code, body, url)
    if code == "uneed":
        return {"estimate": api.check_uneed(body)}
    if code == "agentlaunch":
        api.check_agent(body)
    prior = api.search(code, url)
    if prior:
        return api.lookup(code, prior, url)
    return {}


def execute(record, path, platform, row, publish):
    code = row["code"]
    try:
        checks = preflight(code, row["payload"], record["url"])
    except api.Deferred as exc:
        return dict(row, eligible=False, note=str(exc))
    except BAD_RESPONSE:
        return dict(row, eligible=False, note="发布前查询异常，未提交")
    if checks.get("result"):
        row.update(eligible=False, note="查到已有产品，未重复提交", **checks)
        if publish:
            row["receipt"] = event(
                record, path, platform, "published", row["note"], **checks
            )
        return row
    if not publish:
        return dict(row, **checks)
    return commit_submission(record, path, platform, row)


def commit_submission(record, path, platform, row):
    code = platform["id"]
    if not row.get("resume_id"):
        event(
            record,
            path,
            platform,
            "active",
            "已检查免费条件，开始提交，意外中断须先查回执",
        )
    try:
        if row.get("resume_id"):
            receipt = finish_uneed(record, path, platform, row["resume_id"])
        elif code in editorial.QUEUES:
            facts = editorial.submit(code, row["payload"])
            receipt = event(
                record,
                path,
                platform,
                "submitted",
                "官方接口已接收，等待编辑审核。未确认公开外链",
                **facts,
            )
        elif code == "uneed":
            receipt = schedule_uneed(record, path, platform, row["payload"])
        else:
            item, note = api.submit(code, row["payload"])
            event(record, path, platform, "submitted", note, handle=item)
            receipt = reconcile(record, path, platform, item, note)
    except api.Deferred as exc:
        status = (
            "blocked"
            if code != "uneed" or not latest(record, code).get("tool_id")
            else "draft"
        )
        receipt = event(
            record,
            path,
            platform,
            status,
            str(exc),
            resumable=isinstance(exc, api.QueueBusy),
            product_name=record["profile"]["name"],
        )
    except BAD_RESPONSE:
        receipt = event(
            record,
            path,
            platform,
            "uncertain",
            "提交结果不明确，请查后台或公开页，禁止自动重试",
        )
    return dict(code=code, receipt=receipt)


def schedule_uneed(record, path, platform, data):
    product = api.uneed_step("/products", data)
    api.handle(product["id"])
    event(
        record, path, platform, "draft", "已建档，尚未取得排期", tool_id=product["id"]
    )
    return finish_uneed(record, path, platform, product["id"])


def finish_uneed(record, path, platform, tool_id):
    event(
        record,
        path,
        platform,
        "uncertain",
        "正在申请免费排期，中断后先查后台",
        tool_id=tool_id,
    )
    end = api.schedule(tool_id)
    return event(
        record,
        path,
        platform,
        "scheduled",
        "Uneed 已返回免费排期，发布日需复查",
        scheduled_date=end,
    )


def reconcile(record, path, platform, item, note):
    code = platform["id"]
    try:
        facts = api.lookup(code, item, record["url"])
    except (api.Deferred, *BAD_RESPONSE):
        return dict(latest(record, code), check="暂未核实详情，保留原状态，不重复投递")
    prior = latest(record, code)
    if prior.get("status") == "live":
        old_link = {k: prior[k] for k in ("page", "target", "rel")}
        return event(
            record,
            path,
            platform,
            "live",
            "已更新公开榜单数据，外链按原计划复查",
            link_evidence=old_link,
            **facts,
        )
    return event(
        record,
        path,
        platform,
        "published",
        note + "，已查到公开产品，待核验链接",
        **facts,
    )


def refresh_review(record, path, platform, previous):
    code = platform["id"]
    facts = editorial.inspect_queue(
        code, previous, record["url"], record["profile"]["name"]
    )
    state = facts.get("review_state")
    if state and previous.get("status") not in {"live", "published"}:
        if state == "changes_requested":
            status, note = "blocked", "编辑要求修改，先查看原稿和反馈，不创建新申请"
        else:
            status, note = "rejected", "申请已拒绝或撤回，不自动重投"
        if previous.get("status") == status:
            return dict(code=code, note=note)
        return dict(code=code, receipt=event(record, path, platform, status, note))
    if not facts.get("result"):
        return dict(code=code, note="尚未确认公开产品，原记录保留，不重投")
    if (
        previous.get("status") in {"live", "published"}
        and previous.get("result") == facts["result"]
    ):
        return dict(code=code, receipt=previous)
    if previous.get("status") == "live":
        return dict(code=code, note="产品详情有变化，需要重新核验外链")
    return dict(
        code=code,
        receipt=event(
            record,
            path,
            platform,
            "published",
            "已核对公开产品和网址，待检查页面上的实际外链",
            **facts,
        ),
    )


def refresh(record, path, platform):
    code = platform["id"]
    previous = latest(record, code)
    if code not in api.PATHS or previous.get("status") in {
        "lost",
        "rejected",
        "skipped",
    }:
        return dict(code=code, note="请按平台规则查公开榜单或后台，未重新提交")
    try:
        if code in editorial.QUEUES:
            return refresh_review(record, path, platform, previous)
        item = previous.get("handle") or api.search(code, record["url"])
        if not item:
            return dict(code=code, note="未查到，保留原状态，不重投")
        return dict(
            code=code, receipt=reconcile(record, path, platform, item, "按产品网址核对")
        )
    except (api.Deferred, *BAD_RESPONSE):
        return dict(code=code, note="只读查询暂不可用，原记录保留")


def run_launch(record, path, args, platforms):
    if not record.get("profile"):
        raise ValueError("项目已建档，请先用 save 补齐产品资料后再打榜")
    index = boards()
    selected = list(dict.fromkeys(args.platform or index))
    if args.publish and not args.platform:
        raise ValueError("真实发布必须用 --platform 逐项指定已授权的渠道")
    if not set(selected).issubset(index):
        raise ValueError("请用 boards 查看榜单编号")
    if args.resume_draft and (not args.publish or selected != ["uneed"]):
        raise ValueError(
            "恢复需要 --publish --platform uneed，并且只能恢复已确认未排期的草稿"
        )
    result = []
    for code in selected:
        if args.refresh:
            if code in platforms and (args.platform or latest(record, code)):
                result.append(refresh(record, path, platforms[code]))
            continue
        row = plan_one(record, code, index[code], platforms, args.resume_draft)
        if (args.publish or args.check) and row["eligible"]:
            row = execute(record, path, platforms[code], row, args.publish)
        if (
            args.publish
            and "receipt" not in row
            and code in record["profile"]["recommend"]
        ):
            record.setdefault("launch_checks", {})[code] = dict(
                date=str(date.today()), note=row["note"]
            )
            save_json(path, record)
        result.append(row)
    mode = (
        "publish"
        if args.publish
        else "refresh"
        if args.refresh
        else "check"
        if args.check
        else "plan"
    )
    return dict(site=record["site"], mode=mode, results=result)
