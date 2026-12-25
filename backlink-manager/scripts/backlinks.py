#!/usr/bin/env python3
"""Manage backlink data and explicitly scoped free product launches."""

from __future__ import annotations

import argparse
import fcntl
import json
import logging
import os
import secrets
import string
import sys
from datetime import date
from logging.handlers import RotatingFileHandler
from urllib.parse import urlsplit

from library import (
    ROOT,
    SITES,
    STATES,
    catalog,
    checked_url,
    patch_platform,
    plan,
    read_json,
    save_json,
    save_profile,
    site_key,
)
from launch import boards, run_launch
from packet import next_packet
from opportunities import discover, track_topic
from reports import query_audit, report


def arguments():
    parser = argparse.ArgumentParser(
        description="多站外链资料与进度，默认保存到 ~/Documents/外链管理"
    )
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("report", help="刷新总表并列出到期事项与历史收录情况")
    commands.add_parser("catalog", help="查看已分类的平台和规则")
    audit = commands.add_parser(
        "audit", help="查看历史渠道核验统计，按关键词或结论筛选明细"
    )
    audit.add_argument(
        "keyword", nargs="?", default="", help="平台名、域名、限制或关键字"
    )
    audit.add_argument("--status", help="按本次核验结论过滤，例如 新增免费")
    find = commands.add_parser(
        "discover", help="按关键词查免费渠道、GitHub 专题或候选筛选记录"
    )
    find.add_argument("keyword", nargs="?", default="")
    find.add_argument(
        "--scope", choices=["free", "topics", "screening"], default="free"
    )
    find.add_argument(
        "--group", default="", help="类型、自动化条件、参与线索或筛选结果"
    )
    find.add_argument("--limit", type=int, default=15)
    find.add_argument("--offset", type=int, default=0)
    topic = commands.add_parser("track-topic", help="仅登记本地专题，便于跟踪专项投稿")
    topic.add_argument("repository")
    commands.add_parser("platform", help="从标准输入新增平台或更新规则")
    for name in ("show", "save", "next", "mark"):
        command = commands.add_parser(
            name,
            help={
                "show": "单站进展",
                "next": "生成下一家平台的填写资料",
                "save": "从标准输入保存产品资料",
                "mark": "登记某一平台的处理结果",
            }[name],
        )
        command.add_argument("url")
        if name == "next":
            command.add_argument("--platform", help="查看指定的待提交平台")
        command.add_argument("--key", help="同一域名下的独立项目别名")
    command.add_argument("code")
    command.add_argument("status", choices=STATES)
    command.add_argument("--note", required=True)
    command.add_argument("--facts", help="另附平台核验补丁 JSON，用 - 从标准输入读取")
    command.add_argument("--version", type=int)
    for key in ("page", "target", "rel", "due", "scheduled", "expires"):
        command.add_argument("--" + key)
    commands.add_parser("boards", help="查询榜单及自动发布条件")
    launch = commands.add_parser("launch", help="准备产品打榜，不加选项只做本地预览")
    launch.add_argument("url")
    launch.add_argument("--key")
    launch.add_argument("--platform", action="append", help="榜单编号，可重复使用")
    launch.add_argument(
        "--resume-draft",
        action="store_true",
        help="按原产品编号恢复未排期的 Uneed 草稿",
    )
    operation = launch.add_mutually_exclusive_group()
    operation.add_argument("--check", action="store_true", help="只读查重和条件核对")
    operation.add_argument(
        "--publish", action="store_true", help="仅提交指定且已推荐的免费榜单"
    )
    operation.add_argument(
        "--refresh", action="store_true", help="只读核对远程回执，更新本地记录"
    )
    from channel_cli import commands_for

    commands_for(commands)
    return parser.parse_args()


def site_action(args, platforms):
    url = checked_url(args.url)
    site = site_key(url, args.key)
    path = SITES / site / "record.json"
    record = read_json(path)
    if not record and args.action == "show":
        return dict(site=site, exists=False, tasks=[], follow_up=[])
    if not record and args.action != "save":
        raise ValueError("该网站还没有档案。请先生成资料，勿套用其他网站的进度")
    record = record or dict(site=site, url=url, history={})
    if args.key or args.action in {"save", "mark", "next", "launch"}:
        existing = urlsplit(record["url"])
        given = urlsplit(url)
        if (existing.path.rstrip("/"), existing.query) != (
            given.path.rstrip("/"),
            given.query,
        ):
            raise ValueError("请使用已存项目网址，或用 --key 区分同域名的独立项目")
    if args.action == "launch":
        result = run_launch(record, path, args, platforms)
        if args.publish or args.refresh:
            report(platforms)
        return result
    if args.action == "next":
        return next_packet(
            record, list(plan(record, platforms)), platforms, args.platform
        )
    if args.action == "save":
        save_profile(record, json.load(sys.stdin), platforms)
    if args.action == "mark":
        details = {
            key: getattr(args, key)
            for key in ("page", "target", "rel", "due", "scheduled", "expires")
        }
        from channels import record_outcome

        facts = (
            json.load(sys.stdin)
            if args.facts == "-"
            else json.loads(args.facts)
            if args.facts
            else None
        )
        record_outcome(
            record,
            path,
            platforms[args.code],
            args.status,
            args.note,
            details,
            facts,
            args.version,
        )
        platforms = catalog()
    if args.action == "save":
        save_json(path, record)
    if args.action != "show":
        report(platforms)
    rows = list(plan(record, platforms))
    return dict(
        site=site,
        exists=True,
        url=record["url"],
        path=str(path.parent),
        tasks=rows,
        follow_up=[r for r in rows if r.get("due", "9999") <= str(date.today())],
    )


def run(args):
    if hasattr(args, "channel_command"):
        return args.channel_command(args)
    if args.action == "report":
        return report(catalog())
    if args.action == "boards":
        return boards()
    if args.action == "catalog":
        return catalog()
    if args.action == "audit":
        return query_audit(args.keyword, args.status)
    if args.action == "discover":
        return discover(args.scope, args.keyword, args.group, args.limit, args.offset)
    if args.action == "track-topic":
        channel = track_topic(args.repository)
        report(catalog())
        return channel
    if args.action == "platform":
        return report(patch_platform(json.load(sys.stdin)))
    return site_action(args, catalog())


def setup_log():
    request = "".join(
        secrets.choice(string.ascii_letters + string.digits) for _ in range(16)
    )
    file = RotatingFileHandler(
        ROOT / "operations.log", maxBytes=1024 * 1024, backupCount=2, encoding="utf8"
    )
    logging.basicConfig(
        level=logging.INFO,
        handlers=[file, logging.StreamHandler()],
        format="%(asctime)s %(levelname)s %(thread)d %(name)s request_id="
        + request
        + " %(message)s",
    )
    return logging.getLogger("BacklinkManager")


def main():
    os.umask(0o077)
    args = arguments()
    ROOT.mkdir(parents=True, exist_ok=True)
    if args.action == "serve":
        from channel_http import serve

        serve(args.port)
        return 0
    logger = setup_log()
    try:
        with (ROOT / ".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            result = run(args)
        logger.info(
            "action=%s site=%s platform=%s",
            args.action,
            result.get("site", "-"),
            getattr(args, "code", "-"),
        )
        json.dump(result, sys.stdout, ensure_ascii=False, indent=2)
        sys.stdout.write("\n")
    except Exception as error:
        logger.exception("action=%s error_type=%s", args.action, type(error).__name__)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
