"""Launch a disposable local demo and exercise the production UI in Chromium."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen

from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
base = "http://127.0.0.1:8129"


def exercise(browser):
    page = browser.new_page(viewport={"width": 1440, "height": 920})
    page.set_default_timeout(6500)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("response", lambda r: errors.append(f"{r.status} {r.url}") if r.status >= 400 else None)
    page.on("websocket", lambda ws: errors.append("Credential in URL") if "token=" in ws.url else None)

    def click(name):
        page.get_by_text(name, exact=True).first.click()

    def go(index):
        page.locator("button.nav").nth(index).click()
        page.wait_for_timeout(300)
        assert not errors, errors

    page.route("**/api/health", lambda route: route.abort())
    page.goto(base)
    page.locator(".op-offline").wait_for()
    page.unroute("**/api/health")
    click("Retry")
    page.get_by_text("Open demo workspace", exact=True).wait_for()
    for width, capture in [(320, None), (390, "CAPTURE_MOBILE"), (1440, "CAPTURE_LANDING")]:
        page.set_viewport_size({"width": width, "height": 920})
        assert page.evaluate("document.documentElement.scrollWidth") <= width
        if capture and os.getenv(capture):
            page.screenshot(path=os.environ[capture], full_page=True)
    for language in ("বাংলা", "हिन्दी", "English"):
        click(language)
        page.locator(".op-route:not(.op-review)").wait_for()
    click("Escalation")
    page.locator(".op-review").wait_for()
    for ticket, held in [("unknown request", True), (" HOW do I track my order ", False)]:
        page.get_by_label("Try a sample question").fill(ticket)
        click("Check")
        assert bool(page.locator(".op-review").count()) == held
    for _ in range(2):
        page.get_by_label("Toggle color theme").click()
    click("Voice studio")
    click("View full screen")
    page.locator("dialog img").wait_for()
    page.keyboard.press("Escape")
    click("Sign in")
    page.get_by_label("Show password").click()
    page.get_by_label("Hide password").wait_for()
    page.keyboard.press("Escape")
    click("Open demo workspace")
    click("Manager demo")
    page.wait_for_selector("button.nav")
    assert page.locator("button.nav").count() == 15
    if os.getenv("CAPTURE_OVERVIEW"):
        page.mouse.move(0, 0)
        page.wait_for_timeout(1500)
        page.screenshot(path=os.environ["CAPTURE_OVERVIEW"])
    page.keyboard.press("Control+k")
    page.get_by_label("Search tools").wait_for()
    page.keyboard.type("compliance")
    page.keyboard.press("Enter")
    page.get_by_text("Download IST EOD CSV", exact=True).wait_for()
    go(0)
    page.locator(".review-link").first.click()
    page.wait_for_selector(".ticket")
    for i in range(15):
        go(i)
        print(page.locator("h1").first.inner_text(), flush=True)
    with page.expect_download() as info:
        click("Download IST EOD CSV")
    assert "Shift event" in info.value.path().read_text(encoding="utf-8-sig")
    go(2)
    click("Start Incoming Call")
    page.get_by_text("WS Live", exact=False).first.wait_for()
    click("Request Human Transfer")
    page.get_by_text("Transfer me to a human supervisor", exact=True).first.wait_for()
    click("Finish call")
    page.get_by_text("Start Incoming Call", exact=True).wait_for()
    go(4)
    page.get_by_label("Tenant switcher").select_option("2")
    page.get_by_text("No matching interactions.", exact=True).wait_for()
    click("New Interaction")
    page.locator(".op-intake textarea").fill("What is our enterprise SLA?")
    click("Process Interaction")
    page.locator(".ticket").first.wait_for()
    assert "15-minute" in page.locator("main").inner_text()
    page.get_by_label("Tenant switcher").select_option("1")
    page.locator(".ticket").first.wait_for()
    assert "enterprise SLA" not in page.locator("main").inner_text()
    page.get_by_label("Role view").select_option("exec")
    page.wait_for_selector(".ticket")
    page.get_by_label("Role view").select_option("manager")
    page.wait_for_selector(".stats")
    page.set_viewport_size({"width": 390, "height": 844})
    for i in range(15):
        page.get_by_label("Open navigation").click()
        go(i)
        width = page.evaluate("document.documentElement.scrollWidth")
        if width > 390:
            errors.append(f"Mobile overflow {i}: {width}")
    assert not errors, errors
    print("Desktop, mobile, voice, EOD, intake and role checks passed.")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        env = {k: os.environ[k] for k in ("PATH", "SYSTEMROOT", "HOME") if k in os.environ}
        env.update(STATE_DIR=folder, DEMO="true", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
        cmd = [os.getenv("BACKEND_PYTHON", sys.executable), "-m", "uvicorn", "main:app",
               "--port", "8129", "--log-level", "warning"]
        server = subprocess.Popen(cmd, cwd=root / "backend", env=env)
        try:
            for _ in range(150):
                if server.poll() is not None:
                    raise RuntimeError("Server exited before startup")
                try:
                    with urlopen(base + "/api/health", timeout=1):
                        break
                except OSError:
                    time.sleep(.2)
            else:
                raise RuntimeError("Demo failed to start")
            assert server.poll() is None
            with sync_playwright() as pw:
                exercise(pw.chromium.launch(executable_path=os.getenv("CHROME")))
        finally:
            server.terminate()
            server.wait(timeout=15)
