"""Local isolated regression suite. No external requests or real submissions."""

from pathlib import Path
import csv
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date

BASE = Path(__file__).resolve().parents[1] / "backlink-manager"
CLI = BASE / "scripts" / "backlinks.py"
TODAY = str(date.today())


def profile(url, codes):
    return dict(
        name="Test Brand",
        summary="开发者工具",
        audience="开发者",
        pricing="free",
        categories=["Software"],
        tags=["CLI", "API"],
        features=["Search tools"],
        tagline="Search for projects",
        tagline_short="Search tools",
        short="Search using tags.",
        medium="Choose useful projects based on an initial list of subject tags.",
        long="Import and prioritize your products by topic.",
        sources=[url],
        media=[],
        missing=[],
        recommend={c: "匹配开发受众" for c in codes},
        per_platform={},
    )


class TestChannels(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.env = dict(os.environ, BACKLINK_HOME=tmp.name, BACKLINK_DB="sqlite")

    def cmd(self, *args, data=None, invalid=False):
        p = subprocess.run(
            [sys.executable, "-B", str(CLI), *args],
            env=self.env,
            text=True,
            capture_output=True,
            input=json.dumps(data) if data is not None else None,
            timeout=40,
        )
        if invalid:
            self.assertNotEqual(p.returncode, 0)
            return
        self.assertEqual(p.returncode, 0, p.stderr[-800:])
        return json.loads(p.stdout)

    def test_seed_and_queue(self):
        report = self.cmd("report")
        self.assertEqual(report["free"], report["registry"]["free"])
        self.assertEqual(len(report["no_login_adapters"]), 4)
        self.assertGreaterEqual(report["registry"]["strict"], 5)
        with (self.home / "全部外链网站.csv").open(encoding="utf-8-sig") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(len(rows), len({r["域名"] for r in rows}))
        with (BASE / "references" / "screening.tsv").open() as source:
            self.assertFalse(
                {r["domain"] for r in csv.DictReader(source, delimiter="\t")}
                - {r["域名"] for r in rows}
            )
        self.assertTrue(all(r["名称"] and r["地址"] and r["类型"] for r in rows))
        self.assertEqual(
            {r["domain"] for r in self.cmd("channels", "--portal", "G2")["records"]},
            {"g2.com", "getapp.com", "capterra.com", "softwareadvice.com"},
        )
        self.assertEqual(self.cmd("channels", "--preset", "auto")["matched"], 7)
        self.assertEqual(
            self.cmd("channels", "--preset", "strict", "--verification", "本人操作")[
                "matched"
            ],
            1,
        )
        self.assertEqual(
            self.cmd("channels", "designmunk.com", "--preset", "strict")["matched"], 0
        )
        self.assertEqual(
            self.cmd("channels", "--preset", "free", "--price", "需付费")["matched"], 0
        )
        self.assertEqual(
            self.cmd("channels", "--preset", "free", "--reciprocal", "必须")["matched"],
            0,
        )

    def test_identity_and_edits(self):
        payload = [
            dict(
                url="https://www.registry.example/submit",
                name="Listing",
                kind="软件目录",
                origin="source-a",
            ),
            dict(url="https://registry.example/join", origin="source-b"),
        ]
        result = self.cmd("add-channel", data=payload)
        self.assertEqual(result["created"], 1)
        key = result["records"][0]["id"]
        self.assertEqual(self.cmd("add-channel", data=payload)["created"], 0)
        before = self.cmd("channel", "registry.example")
        self.assertIn("https://registry.example/join", before["aliases"])
        self.assertFalse(before["eligible"])
        self.cmd("review", key, data=dict(stage="已核验", price="免费"), invalid=True)
        self.cmd("review", key, data=dict(quality="高"), invalid=True)
        self.cmd("review", key, data=dict(automation="免登录直投"), invalid=True)
        self.cmd(
            "review", key, data=dict(url="https://other.example/join"), invalid=True
        )
        self.cmd(
            "add-channel",
            data=[
                dict(url="aaa.example"),
                dict(url="https://bb.example/?token=private"),
            ],
            invalid=True,
        )
        self.cmd("channel", "aaa.example", invalid=True)
        self.cmd(
            "review",
            key,
            data=dict(
                price="免费",
                reciprocal="必须",
                stage="已核验",
                source="https://registry.example/pricing",
            ),
        )
        self.cmd(
            "review",
            key,
            "--version",
            str(before["version"]),
            data=dict(verification="无需"),
            invalid=True,
        )
        row = self.cmd("channel", key)
        self.assertFalse(row["eligible"])
        self.assertEqual(row["revisions"][0]["changes"]["reciprocal"][1], "必须")
        self.assertEqual(self.cmd("catalog")[key]["mode"], "附加条件")
        self.cmd(
            "review",
            key,
            data=dict(
                reciprocal="无需",
                verification="无需",
                automation="表单可自动",
                login="无需",
                sample="https://registry.example/apps/a",
                target="sample.example",
                observed="普通直链",
                form="可见网址框",
                sample_checked=TODAY,
                link_policy="免费普通直链",
            ),
        )
        updated = self.cmd("channel", key)
        self.assertTrue(updated["strict"] and updated["auto"])
        self.assertIn(self.cmd("catalog")[key]["mode"], ["免费发布", "免费排队"])
        self.assertEqual(self.cmd("discover", "registry.example")["matched"], 1)
        self.cmd("review", key, data=dict(price="需付费"))
        self.assertFalse(self.cmd("channel", key)["eligible"])
        self.assertEqual(self.cmd("discover", "registry.example")["matched"], 0)

    def test_feedback_loop(self):
        code = "aitoolseekers"
        site = "https://first.example/"
        second = "https://second.example/"
        for url in (site, second):
            self.cmd("save", url, data=profile(url, ["launchfree", code]))
        self.assertEqual(self.cmd("next", site)["platform"]["id"], code)
        self.cmd(
            "mark",
            site,
            code,
            "submitted",
            "--note",
            "已提交",
            "--facts",
            "-",
            data=dict(wait="一周", email="需要"),
        )
        self.assertEqual(self.cmd("next", site)["platform"]["id"], "launchfree")
        self.assertEqual(self.cmd("next", second)["platform"]["id"], code)
        first_tasks = {task["code"]: task for task in self.cmd("show", site)["tasks"]}
        second_tasks = {task["code"]: task for task in self.cmd("show", second)["tasks"]}
        self.assertEqual(first_tasks[code]["status"], "submitted")
        self.assertIn("due", first_tasks[code])
        self.assertEqual(second_tasks[code]["status"], "ready")
        self.assertEqual(
            self.cmd("channels", code, "--project", "first.example", "--unused")[
                "matched"
            ],
            0,
        )
        self.cmd(
            "mark",
            site,
            code,
            "live",
            "--note",
            "错误结果",
            "--page",
            "https://aitoolseekers.com/submit",
            "--target",
            site,
            "--facts",
            "-",
            data=dict(quality="低", quality_reason="不应保存"),
            invalid=True,
        )
        self.assertEqual(self.cmd("channel", code)["quality"], "高")
        self.cmd(
            "mark",
            site,
            code,
            "live",
            "--note",
            "已核实",
            "--page",
            "https://aitoolseekers.com/tools/first",
            "--target",
            site,
            "--rel",
            "nofollow",
        )
        row = self.cmd("channel", code)
        self.assertEqual(
            (row["live"], row["wait"], row["last_rel"], len(row["history"])),
            (1, "一周", "nofollow", 2),
        )
        self.assertEqual(self.cmd("channel", code)["observed"], "普通直链")
        self.cmd("mark", site, code, "lost", "--note", "网站不再展示")
        self.assertEqual(self.cmd("channel", code)["live"], 0)
        self.cmd(
            "mark",
            second,
            code,
            "blocked",
            "--note",
            "发现强制反链",
            "--facts",
            "-",
            data=dict(reciprocal="必须"),
        )
        self.assertEqual(self.cmd("channels", code, "--preset", "strict")["matched"], 0)
        self.assertEqual(self.cmd("channel", code)["projects"], 2)
        for url, expected in ((site, "lost"), (second, "blocked")):
            tasks = {task["code"]: task for task in self.cmd("show", url)["tasks"]}
            self.assertEqual(tasks[code]["status"], expected)
        self.assertNotIn("first.example", json.dumps(self.cmd("show", second)))

    def test_shared_and_automatic(self):
        site = "https://indie.example/"
        codes = ["launchfree", "orblaunch", "builtindie"]
        for code in codes[:2]:
            self.cmd(
                "review",
                code,
                data=dict(portal="same", portal_url="https://portal.example/submit"),
            )
        self.cmd("save", site, data=profile(site, codes))
        self.assertEqual(
            self.cmd(
                "channels", "--portal", "same", "--project", "indie.example", "--unused"
            )["matched"],
            1,
        )
        self.cmd("mark", site, "launchfree", "submitted", "--note", "一次投递")
        self.assertEqual(
            self.cmd(
                "channels", "--portal", "same", "--project", "indie.example", "--unused"
            )["matched"],
            0,
        )
        self.assertEqual(self.cmd("next", site)["platform"]["id"], "builtindie")
        self.cmd("review", "builtindie", data=dict(verification="人机验证"))
        self.assertFalse(
            self.cmd("launch", site, "--platform", "builtindie")["results"][0][
                "eligible"
            ]
        )
        self.assertEqual(self.cmd("channels", "--preset", "auto")["matched"], 6)
        self.assertEqual(len(self.cmd("report")["no_login_adapters"]), 3)
        self.assertTrue(self.cmd("channel", "builtindie")["eligible"])


if __name__ == "__main__":
    unittest.main()
