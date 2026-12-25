"""Exercise an isolated PostgreSQL restore through the actual HTTP handlers."""

import json
import os
from pathlib import Path
import sys
import tempfile
import threading
from http.server import ThreadingHTTPServer
from urllib.request import Request, urlopen

from test_channels import profile


def exercise(service):
    origin = f"http://127.0.0.1:{service.server_port}"

    def call(path, method="GET", body=None, code="000000", resource="channels"):
        request = Request(
            origin + "/api/" + resource + path,
            method=method,
            data=None if body is None else json.dumps(body).encode(),
            headers={"Origin": origin, "X-Channel-Client": "local",
                     "Content-Type": "application/json"},
        )
        request.add_header("X-Request-ID", "project-pg-check")
        with urlopen(request, timeout=30) as response:
            result = json.load(response)
            assert result["code"] == code, result["message"]
            assert response.headers["X-Request-Id"] == result["request_id"] == "project-pg-check"
            return result["data"]

    url = "https://pg-test.example/"
    new_project = {"url": url, "profile": profile(url, ["launchfree"])}
    assert call("", "POST", new_project, resource="projects")["created"]
    before = call("?limit=1")["matched"]
    sample = {"url": "https://pg-check.example/submit", "name": "PG 验证",
              "kind": "设计展示", "origin": "迁移测试"}
    assert call("", "POST", sample)["created"]
    assert not call("", "POST", sample)["created"]
    assert call("?limit=1")["matched"] == before + 1
    path = "/launchfree"
    old = call(path)
    update = {"version": old["version"], "wait": "7天"}
    call(path, "PATCH", update)
    call(path, "PATCH", update, "010001")
    new = call(path)
    assert new["version"] == old["version"] + 1 and new["wait"] == "7天"
    assert len(new["revisions"]) == len(old["revisions"]) + 1
    assert new["revisions"][0]["changes"]["wait"][1] == "7天"
    call(path + "/outcomes", "POST", {
        "project": "pg-test.example", "status": "submitted", "note": "等待审核",
        "facts": {"wait": "8天"}, "version": new["version"],
    })
    saved = call(path)
    assert saved["pending"] == 1 and saved["wait"] == "8天"
    assert saved["version"] == new["version"] + 1
    assert call("?project=pg-test.example&unused=1&q=launchfree.io")["matched"] == 0
    assert not call("", "POST", {"url": url}, resource="projects")["created"]
    saved_project = call("/pg-test.example", resource="projects")
    assert saved_project["history"]["launchfree"][0]["status"] == "submitted"


def main():
    if os.environ.get("PGDATABASE") != "backlink_manager_check" or not __debug__:
        raise RuntimeError("仅允许在专用的恢复测试库启用断言运行")
    scripts = Path(__file__).resolve().parents[1] / "backlink-manager/scripts"
    sys.path.insert(0, str(scripts))
    with tempfile.TemporaryDirectory(prefix="isolated-backlinks-") as home:
        os.environ.update(BACKLINK_DB="postgresql", BACKLINK_HOME=home)
        import registry_store
        from channel_http import Handler, logging_setup

        with registry_store.session() as db:
            assert db.execute("SELECT current_database()").fetchone()[0] == "backlink_manager_check"
        logging_setup()
        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as service:
            thread = threading.Thread(target=service.serve_forever, daemon=True)
            thread.start()
            try:
                exercise(service)
            finally:
                service.shutdown()
                thread.join()
        assert not (Path(home) / "channels.sqlite3").exists()


if __name__ == "__main__":
    main()
