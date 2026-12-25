"""Optional local browser smoke test. Uses a disposable QwenPaw and scripted HTTP model."""

import json
import runpy
from contextlib import ExitStack
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright
from qwenpaw_host import Server, answer, check, token


def main():
    root = Path(__file__).resolve().parents[1]
    build = runpy.run_path(str(root / "integrations/qwenpaw/build.py"))["build"]
    with ExitStack() as stack:
        server = Server(stack)
        check(server.upload(build())["loaded"], "zip load")
        cid = server.api(
            "/chats",
            {
                "session_id": token(),
                "name": "Atlas",
                "channel": "console",
                "user_id": "default",
            },
        )["id"]
        server.api(
            "/chats/" + cid + "/model",
            {"provider_id": "alpha", "model": "ts-alpha"},
            "PUT",
            cid,
        )
        server.api(
            "/timeslip/control", {"op": "enable", "chatId": cid, "rev": ""}, cid=cid
        )
        pw = stack.enter_context(sync_playwright())
        browser = pw.chromium.launch(channel="chrome", headless=True)
        stack.callback(browser.close)
        page = browser.new_page(locale="en-US", viewport={"width": 1140, "height": 860})
        page.route(
            "**/*",
            lambda r: (
                r.continue_()
                if urlsplit(r.request.url).hostname in {"127.0.0.1", "localhost"}
                else r.abort()
            ),
        )
        page.set_default_timeout(12000)
        page.goto(f"{server.url}/chat/{cid}")
        header = page.locator(".tm-trigger")
        panel = page.locator(".tm-panel")
        picker = panel.locator("select")
        log = page.locator(".tm-log")
        draft = page.locator("textarea.qwenpaw-sender-input").last

        def click(label):
            panel.get_by_role("button", name=label, exact=True).click()

        def send(prompt, reply, receipt):
            server.script = [answer(reply)]
            draft.fill(prompt)
            draft.press("Enter")
            expect(log).to_contain_text(reply, timeout=15000)
            expect(page.get_by_text(receipt, exact=False)).to_have_count(1)

        expect(header).to_contain_text("Main")
        # Real user data can be identical to labels in the other language.
        send("采用", "设置", "Protected by TimeSlip.")
        header.click()
        click("Settings")
        expect(picker).to_have_value("auto")
        picker.select_option("zh")
        expect(header).to_contain_text("主线")
        page.reload()
        expect(header).to_contain_text("主线")
        send("second prompt", "second reply", "本轮由 TimeSlip 保护")
        header.click()
        click("设置")
        picker.select_option("auto")
        expect(header).to_contain_text("Main")
        page.evaluate("localStorage.setItem('language', 'zh-CN')")
        expect(header).to_contain_text("主线")
        picker.select_option("en")
        click("Close")
        expect(log).to_contain_text("采用")
        expect(log).to_contain_text("设置")
        log.get_by_text("Try another way", exact=True).nth(1).click()
        expect(header).to_contain_text("Attempt 1")
        expect(draft).to_have_value("second prompt")
        expect(log).not_to_contain_text("second reply")
        page.get_by_role("button", name="← Main").click()
        expect(log).to_contain_text("second reply")
        log.locator(".tm-back").nth(1).click()
        expect(log).not_to_contain_text("second reply")
        page.get_by_role("button", name="Undo rewind").click()
        expect(log).to_contain_text("second reply")
        check(
            len(server.wire) == 2 and not server.unexpected, "unexpected model traffic"
        )
        payloads = json.dumps(server.wire, ensure_ascii=False)
        for marker in (
            "本轮由 TimeSlip 保护",
            "Protected by TimeSlip.",
            "timeslip.market.language",
            "/timeslip en ",
            "/timeslip zh ",
        ):
            check(marker not in payloads, "UI state appeared in model traffic")
        print(
            "PASS · host locale, persistence, both receipts, original text, fork, rewind, undo"
        )


if __name__ == "__main__":
    main()
