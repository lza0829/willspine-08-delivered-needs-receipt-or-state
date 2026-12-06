from pathlib import Path
from playwright.sync_api import sync_playwright

HS = next(Path("/home/node/.cache/ms-playwright").glob(
    "chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell"))
print("binary:", HS, HS.exists())

with sync_playwright() as pw:
    browser = pw.chromium.launch(
        headless=True,
        executable_path=str(HS),
        args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu", "--enable-logging=stderr", "--v=1"],
    )
    print("launched, version:", browser.version)
    page = browser.new_page()
    page.on("console", lambda m: print("CONSOLE", m.type, m.text[:200]))
    page.on("crash", lambda: print("PAGE CRASHED"))
    try:
        page.goto("about:blank", timeout=15000)
        print("about:blank ok, title=", page.title())
        page.goto("http://127.0.0.1:5173/", wait_until="domcontentloaded", timeout=20000)
        print("vite ok, title=", page.title())
        print("body head:", page.evaluate("document.body ? document.body.innerText.slice(0,120) : 'no body'"))
    except Exception as e:
        print("GOTO ERROR:", type(e).__name__, str(e)[:500])
    finally:
        browser.close()
print("done")
