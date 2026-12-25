"""CLI for inspecting, importing and reviewing shared channel data."""

from __future__ import annotations
import json
import sys
import channels
from channel_rules import PRESETS, CHOICES
from library import catalog
from reports import report


def commands_for(commands):
    query = commands.add_parser("channels", help="查询全部渠道及实投经验，按项目排重")
    query.add_argument("q", nargs="?", default="")
    query.add_argument("--preset", choices=list(PRESETS), default="all")
    for field in ("project", "kind", "observed", "board", "portal", *CHOICES):
        query.add_argument("--" + field, choices=CHOICES.get(field))
    query.add_argument("--auto", action="store_const", const="1")
    query.add_argument("--unused", action="store_const", const="1")
    query.add_argument("--limit", type=int, default=15)
    query.add_argument("--offset", type=int, default=0)
    query.add_argument(
        "--sort", choices=["priority", "recent", "oldest"], default="priority"
    )
    query.set_defaults(channel_command=dispatch)
    for name, help_text in (
        ("channel", "查看单家网站、核验历史和项目记录"),
        ("add-channel", "从标准输入登记网址或批量发现记录"),
        ("review", "为平台写入核验信息，标准输入接收 JSON 对象"),
        ("filters", "查询可用筛选条件、数量及项目"),
    ):
        cmd = commands.add_parser(name, help=help_text)
        if name in ("channel", "review"):
            cmd.add_argument("id")
        if name == "review":
            cmd.add_argument("--version", type=int)
        cmd.set_defaults(channel_command=dispatch)
    collect = commands.add_parser(
        "mine", help="从 GitHub 目录合集提取候选，保留来源，不发布"
    )
    collect.add_argument("--repo", action="append", help="仓库作者，可重复选择")
    collect.set_defaults(channel_command=dispatch)
    serve = commands.add_parser("serve", help="启动本机查询与更新服务")
    serve.add_argument("--port", type=int, default=8765)


def dispatch(args):
    if args.action == "mine":
        from github_sources import mine

        result = mine(args.repo)
        report(catalog())
        return result
    if args.action == "channels":
        params = {
            k: v
            for k, v in vars(args).items()
            if v is not None and k not in {"action", "channel_command"}
        }
        return channels.query(params)
    if args.action == "channel":
        return channels.detail(args.id)
    if args.action == "filters":
        return channels.options()
    if args.action == "add-channel":
        result = channels.add(json.load(sys.stdin))
    else:
        result = channels.update(args.id, json.load(sys.stdin), args.version)
    report(catalog())
    return result
