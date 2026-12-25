"""Runs only against the disposable catalog on the test port."""

import os
from playwright.sync_api import sync_playwright, expect

assert "isolated-backlinks-" in os.environ["BACKLINK_HOME"]
with sync_playwright() as pl:
    browser = pl.chromium.launch()
    page = browser.new_page(viewport={"width": 1420, "height": 900})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.set_default_timeout(7500)
    page.goto("http://127.0.0.1:" + os.environ["CHANNEL_TEST_PORT"])
    expect(page.locator("#rows tr")).to_have_count(20)
    page.screenshot(path="desktop.png")
    page.locator("#views button").filter(has_text="三条件优先").click()
    expect(page.locator("#rows tr")).to_have_count(5)
    page.locator("#q").fill("aitoolseekers")
    expect(page.locator("#rows tr")).to_have_count(1)
    page.locator("#rows tr").first.click()
    expect(page.locator("#sheet")).to_contain_text("免费普通直链")
    page.locator("#close").click()
    page.locator("#views button").filter(has_text="全部平台").click()
    page.locator("#clear").click()
    page.locator("#q").fill("G2")
    page.locator("#add").click()
    page.locator('[name="url"]').fill("https://sample-portal.example/submit")
    page.locator('[name="name"]').fill("Sample Portal")
    page.locator('[name="kind"]').fill("设计展示")
    page.locator('[name="origin"]').fill("测试资料")
    page.locator("form button[type=submit]").click()
    expect(page.locator("#subtitle")).to_contain_text("已保存")
    page.locator(".switch button").filter(has_text="核验更新").click()
    page.locator('[name="price"]').select_option("需付费")
    page.locator('[name="reciprocal"]').select_option("必须")
    page.locator('[name="verification"]').select_option("人机验证")
    page.locator('[name="source"]').fill("https://sample-portal.example/pricing")
    page.locator('[name="stage"]').select_option("已核验")
    page.locator("form button[type=submit]").click()
    expect(page.locator(".memo")).to_contain_text("暂不加入")
    page.locator(".switch button").filter(has_text="历史记录").click()
    expect(page.locator("#sheet")).to_contain_text("需付费")
    page.locator("#close").click()
    page.locator("#q").fill("sample-portal.example")
    page.locator("#price").select_option("需付费")
    page.locator("#verification").select_option("人机验证")
    expect(page.locator("#rows tr")).to_have_count(1)
    with page.expect_download() as action:
        page.locator("#export").click()
    assert "sample-portal.example" in action.value.path().read_text()
    page.set_viewport_size({"width": 390, "height": 844})
    page.screenshot(path="mobile.png")
    assert page.evaluate("document.documentElement.scrollWidth") <= 390
    assert not errors, errors
    browser.close()
