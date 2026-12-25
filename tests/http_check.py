"""Use the test server's isolated data. Never contact an external platform."""

import os
import json
import subprocess
import sys
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from test_channels import profile, CLI
import re


def call(path, data=None, method="GET", expected="000000", origin=None):
    headers = {"Content-Type": "application/json", "X-Channel-Client": "local"}
    if origin:
        headers["Origin"] = origin
    req = Request(
        "http://127.0.0.1:" + os.environ["CHANNEL_TEST_PORT"] + "/api/" + path,
        data=json.dumps(data).encode() if data is not None else None,
        headers=headers,
        method=method,
    )
    try:
        res = urlopen(req, timeout=10)
    except HTTPError as exc:
        res = exc
    x = json.load(res)
    assert x["code"] == expected and re.fullmatch("[a-zA-Z0-9]{16}", x["request_id"]), (
        x.get("message")
    )
    assert res.headers["X-Request-Id"] == x["request_id"]
    if expected == "010404":
        assert res.status == 404
    else:
        assert res.status == 200
    return x["data"]


assert (
    Path(os.environ["BACKLINK_HOME"]).resolve().name.startswith("isolated-backlinks-")
)
url = "https://tester.example/"
subprocess.run(
    [sys.executable, "-B", CLI, "save", url],
    input=json.dumps(profile(url, ["launchfree"])),
    text=True,
    check=True,
    capture_output=True,
)
call("channels/invalid.example", expected="010404")
call(
    "channels/launchfree",
    {"quality": "低"},
    "PATCH",
    "010002",
    "https://other.example/",
)
r = call("channels/launchfree")
call("channels/launchfree", dict(version=999999, quality="低"), "PATCH", "010001")
assert r["id"] == "launchfree"
call(
    "channels/launchfree/outcomes",
    dict(
        project="tester.example",
        status="submitted",
        note="等待审核",
        facts={"wait": "8天"},
    ),
    "POST",
)
assert call("channels/launchfree")["pending"] == 1
call(
    "channels/launchfree/outcomes",
    dict(
        project="tester.example",
        status="live",
        note="检查成功",
        page="https://launchfree.io/listings/tester",
        target=url,
        rel="nofollow",
    ),
    "POST",
)
d = call("channels/launchfree")
assert (
    d["live"] == 1
    and d["last_rel"] == "nofollow"
    and not d["strict"]
    and d["wait"] == "8天"
)
assert call("channels?project=tester.example&unused=1&q=launchfree.io")["matched"] == 0
assert not call("channels?auto=1&preset=strict")["matched"]
assert call("channels/export?preset=auto")["csv"].count("\n") == 8
