"""Loopback-only directory service. No HTTP route can publish externally."""

from __future__ import annotations
import contextvars
import re
import fcntl
import json
import logging
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from logging.handlers import RotatingFileHandler
from urllib.parse import parse_qsl, unquote, urlsplit
import secrets
import string
import time

import channels
import project_requests
import projects
from library import ROOT, BASE, STATES, catalog
from reports import report

ERRORS = {
    "ok": ("000000", "成功", 200),
    "missing": ("010404", "未找到资源", 404),
    "input": ("010001", "请检查查询或更新条件", 200),
    "local": ("010002", "服务只允许本机同源操作", 200),
    "large": ("010003", "请求过大，请拆分后提交", 200),
    "unknown": ("999999", "服务暂时不可用，请查看服务日志", 500),
}
ASSETS = {
    "/": ("directory.html", "text/html"),
    "/app.js": ("directory.js", "text/javascript"),
    "/app.css": ("directory.css", "text/css"),
}
log = logging.getLogger("ChannelService")
request_id = contextvars.ContextVar("request_id", default="-")
MAX_BODY = 4 * 1024 * 1024


class RequestLog(logging.Filter):
    def filter(self, record):
        record.request_id = request_id.get()
        return True


def logging_setup():
    log.setLevel(logging.INFO)
    log.propagate = False
    formatter = logging.Formatter(
        "%(asctime)s %(levelname)s %(thread)d %(name)s request_id=%(request_id)s %(message)s"
    )
    for handler in [
        RotatingFileHandler(
            ROOT / "service.log",
            maxBytes=4 * 1024 * 1024,
            backupCount=3,
            encoding="utf8",
        ),
        logging.StreamHandler(),
    ]:
        handler.addFilter(RequestLog())
        handler.setFormatter(formatter)
        log.addHandler(handler)


class ServiceError(Exception):
    def __init__(self, key):
        self.key = key
        super().__init__(ERRORS[key][1])


def project_request(method, parts, params, body):
    if params:
        raise ValueError("项目接口不接受额外查询参数")
    if method == "GET" and len(parts) == 2:
        return {"projects": projects.listing()}
    if method == "GET" and len(parts) == 3:
        return projects.detail(project_requests.project_id(parts[2]))
    if method == "POST" and len(parts) == 2:
        result = projects.create(**project_requests.creation(body))
        if result["created"]:
            report(catalog())
        return result
    raise ServiceError("missing")


def dispatch(method, path, params, body):
    parts = path.strip("/").split("/")
    if parts[:2] == ["api", "projects"]:
        return project_request(method, parts, params, body)
    if method == "GET" and path == "/api/filters":
        return dict(**channels.options(), states=STATES)
    if parts[:2] != ["api", "channels"]:
        raise ServiceError("missing")
    if method == "GET" and len(parts) == 2:
        return channels.query(params)
    if method == "GET" and path == "/api/channels/export":
        from reports import registry_csv

        return {"csv": registry_csv(channels.query(params, full=True))}
    if method == "GET" and len(parts) == 3:
        return channels.detail(parts[2], params.get("project", ""))
    if method == "POST" and len(parts) == 2:
        data = channels.add(body)
    elif method == "PATCH" and len(parts) == 3 and isinstance(body, dict):
        version = body.pop("version", None)
        data = channels.update(parts[2], body, version)
    elif (
        method == "POST"
        and len(parts) == 4
        and parts[3] == "outcomes"
        and isinstance(body, dict)
    ):
        data = channels.outcome(parts[2], body)
    else:
        raise ServiceError("missing")
    report(catalog())
    return data


def read_params(handler):
    value = urlsplit(handler.path)
    path = unquote(value.path)
    params = dict(parse_qsl(value.query, max_num_fields=32))
    port = handler.server.server_port
    hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
    host = handler.headers.get("Host")
    origin = handler.headers.get("Origin")
    if host not in hosts or (origin and origin != "http://" + host):
        raise ServiceError("local")
    if handler.command == "GET":
        return path, params, None
    if (
        handler.headers.get("X-Channel-Client") != "local"
        or handler.headers.get_content_type() != "application/json"
    ):
        raise ServiceError("local")
    size = int(handler.headers.get("Content-Length", 0))
    if not 0 < size <= MAX_BODY:
        raise ServiceError("large")
    return path, params, json.loads(handler.rfile.read(size))


def preview(value):
    if isinstance(value, list):
        return {
            "count": len(value),
            "fields": list(value[0])[:20]
            if value and isinstance(value[0], dict)
            else [],
        }
    if not isinstance(value, dict):
        return {}
    return {
        k: (
            v
            if k
            in {
                "id",
                "status",
                "preset",
                "version",
                "stage",
                "price",
                "sort",
                "limit",
                "offset",
                "matched",
                "total",
                "created",
                "review",
                "login",
                "quality",
                "automation",
                "reciprocal",
                "verification",
            }
            else "已省略"
        )
        for k, v in value.items()
    }


def safe_log(data):
    return (
        json.dumps(preview(data), ensure_ascii=False)
        .encode("utf8")[:1024]
        .decode("utf8", "ignore")
    )


class Handler(BaseHTTPRequestHandler):
    server_version = "LocalChannels"
    sys_version = ""

    def log_message(self, *args):
        pass

    def respond(self, payload, kind, status=200):
        self.send_response(status)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Request-Id", request_id.get())
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
        )
        self.end_headers()
        self.wfile.write(payload)

    def handle_api(self):
        start = time.monotonic()
        path, params, body = read_params(self)
        log.info(
            "user_id=local method=%s path=%s params=%s body=%s",
            self.command,
            path.split("/")[1:3],
            safe_log(params),
            safe_log(body),
        )
        if self.command == "GET" and path in ASSETS:
            file, kind = ASSETS[path]
            data = (BASE / "assets" / file).read_bytes()
            log.info("response=asset bytes=%s", len(data))
            self.respond(data, kind)
            return
        with (ROOT / ".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_SH if self.command == "GET" else fcntl.LOCK_EX)
            result = dispatch(self.command, path, params, body)
        log.info("user_id=local elapsed_ms=%s", int((time.monotonic() - start) * 1000))
        self.reply("ok", result)

    def reply(self, key, data=None, message=None):
        code, default, status = ERRORS[key]
        content = json.dumps(
            dict(
                code=code,
                message=message or default,
                data=data,
                request_id=request_id.get(),
            ),
            ensure_ascii=False,
        ).encode()
        log.info(
            "user_id=local response=%s data=%s bytes=%d",
            code,
            safe_log(data),
            len(content),
        )
        self.respond(content, "application/json", status)

    def process(self):
        incoming_id = self.headers.get("X-Request-ID", "")
        if not re.fullmatch(r"[A-Za-z0-9_.:-]{1,96}", incoming_id):
            incoming_id = "".join(
                secrets.choice(string.ascii_letters + string.digits) for _ in range(16)
            )
        token = request_id.set(incoming_id)
        self.connection.settimeout(20)
        try:
            self.handle_api()
        except (BrokenPipeError, ConnectionResetError):
            log.info("client=disconnected")
        except ServiceError as exc:
            log.exception("user_id=local error_type=%s", type(exc).__name__)
            self.reply(exc.key)
        except (ValueError, TypeError, KeyError, AttributeError) as exc:
            log.exception("user_id=local error_type=%s", type(exc).__name__)
            missing = str(exc).startswith("未找到")
            message = (
                str(exc)
                if isinstance(exc, ValueError)
                and not isinstance(exc, json.JSONDecodeError)
                else None
            )
            self.reply("missing" if missing else "input", message=message)
        except Exception as exc:
            log.exception("user_id=local error_type=%s", type(exc).__name__)
            self.reply("unknown")
        finally:
            request_id.reset(token)

    do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = do_OPTIONS = process


def serve(port=8765):
    os.umask(0o077)
    logging_setup()
    with ThreadingHTTPServer(("127.0.0.1", port), Handler) as server:
        request_id.set(
            "".join(
                secrets.choice(string.ascii_letters + string.digits) for _ in range(16)
            )
        )
        log.info("本地查询服务已启动 http://127.0.0.1:%s/", server.server_port)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            log.info("本地服务已停止")
