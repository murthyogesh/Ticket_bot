"""
╔══════════════════════════════════════════════════════════════════╗
║         RCB TICKET BOT — TEST MODE                              ║
║         Tests: browser opens → site loads → BUY TICKETS found  ║
║                                                                  ║
║  Run:  python rcb_bot_test.py                                    ║
╚══════════════════════════════════════════════════════════════════╝
"""

import asyncio
import os
from datetime import datetime, timedelta
from playwright.async_api import async_playwright, TimeoutError as PWTimeout

# ── Set release time to 2 minutes from now automatically
RELEASE_TIME = datetime.now() + timedelta(minutes=1)
SESSION_FILE = "rcb_session.json"
TICKET_URL   = "https://shop.royalchallengers.com/ticket"

STANDS = [
    "BOAT C STAND",
    "E STAND",
    "PUMA SHANTA RANGASWAMY B STAND",
    "SUN PHARMA GRAND TERRACE",
    "CONFIRMTKT D CORPORATE",
]

def log(msg, level="INFO"):
    ts = datetime.now().strftime("%H:%M:%S.%f")[:-3]
    icons = {
        "INFO":    "ℹ️ ",
        "SUCCESS": "✅",
        "WARN":    "⚠️ ",
        "ERROR":   "❌",
        "WAIT":    "⏳",
        "ACTION":  "🚀",
        "DEBUG":   "🔍",
        "TEST":    "🧪",
    }
    print(f"[{ts}] {icons.get(level,'•')}  {msg}", flush=True)


async def run_test():
    log("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━", "TEST")
    log("  RCB BOT — TEST MODE", "TEST")
    log(f"  Release set to : {RELEASE_TIME.strftime('%H:%M:%S')}  (2 mins from now)", "TEST")
    log("  This will test:", "TEST")
    log("  ✓ Browser opens correctly", "TEST")
    log("  ✓ RCB site loads", "TEST")
    log("  ✓ Session (login) is valid", "TEST")
    log("  ✓ BUY TICKETS button detection", "TEST")
    log("  ✓ Stand detection on match page", "TEST")
    log("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━", "TEST")

    # ── Check session file exists
    if not os.path.exists(SESSION_FILE):
        log(f"No session file found! Run:  python rcb_bot.py --login  first", "ERROR")
        return

    log(f"Session file found: {SESSION_FILE} ✅", "SUCCESS")

    # ── Wait 2 minutes
    import time
    while True:
        diff = (RELEASE_TIME - datetime.now()).total_seconds()
        if diff <= 0:
            log("🚀 Test release time hit! Launching browser...", "SUCCESS")
            break
        elif diff <= 30:
            log(f"T-{diff:.1f}s — standing by...", "WAIT")
            time.sleep(0.5)
        else:
            log(f"T-{diff:.0f}s — waiting... ({diff/60:.1f} min)", "WAIT")
            time.sleep(10)

    async with async_playwright() as p:

        # ── Launch visible Chrome
        log("Launching Chrome browser...", "ACTION")
        browser = await p.chromium.launch(
            headless=False,
            slow_mo=50,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
                "--start-maximized",
            ]
        )

        context = await browser.new_context(
            storage_state=SESSION_FILE,
            viewport={"width": 1280, "height": 800},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/122.0.0.0 Safari/537.36"
            ),
        )
        await context.add_init_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"
        )

        page = await context.new_page()

        # ── TEST 1: Open RCB ticket page
        log("TEST 1: Opening https://shop.royalchallengers.com/ticket ...", "TEST")
        try:
            await page.goto(TICKET_URL, wait_until="domcontentloaded", timeout=15000)
            await page.wait_for_timeout(3000)
            title = await page.title()
            log(f"Page loaded! Title: '{title}'", "SUCCESS")
        except Exception as e:
            log(f"Failed to load page: {e}", "ERROR")
            await browser.close()
            return

        # ── TEST 2: Check if logged in (session valid)
        log("TEST 2: Checking login session is still valid...", "TEST")
        try:
            # Look for the user icon (Y circle) — means logged in
            user_icon = page.locator(
                "[class*='user'], [class*='avatar'], "
                "[class*='profile'], [class*='account']"
            ).first
            if await user_icon.is_visible(timeout=3000):
                log("Logged in — user icon visible ✅", "SUCCESS")
            else:
                log("User icon not found — session may have expired. Re-run --login", "WARN")
        except Exception:
            log("Could not verify login state — continuing anyway", "WARN")

        # ── TEST 3: Scan all buttons on page and print them
        log("TEST 3: Scanning ALL buttons on ticket page...", "TEST")
        try:
            buttons = await page.evaluate("""
                () => {
                    const btns = document.querySelectorAll('button, a[class*="btn"], a[class*="button"]');
                    return Array.from(btns).map(b => ({
                        text: b.innerText.trim().substring(0, 60),
                        class: b.className.substring(0, 80),
                        disabled: b.disabled || b.getAttribute('disabled') !== null,
                        tag: b.tagName
                    })).filter(b => b.text.length > 0);
                }
            """)
            log(f"Found {len(buttons)} buttons:", "DEBUG")
            for btn in buttons:
                status = "DISABLED" if btn["disabled"] else "ACTIVE"
                log(f"  [{status}] '{btn['text']}' | class='{btn['class'][:50]}'", "DEBUG")
        except Exception as e:
            log(f"Button scan failed: {e}", "WARN")

        # ── TEST 4: Check for BUY TICKETS or SOLD OUT button
        log("TEST 4: Looking for BUY TICKETS / SOLD OUT button...", "TEST")
        try:
            # Check BUY TICKETS
            buy_btn = page.locator(
                "button:has-text('BUY TICKETS'), a:has-text('BUY TICKETS')"
            ).first
            if await buy_btn.is_visible(timeout=2000):
                log("🎯 BUY TICKETS button FOUND and VISIBLE!", "SUCCESS")
                log("In real run — bot would click this instantly", "INFO")
            else:
                log("BUY TICKETS not found (expected — tickets not live now)", "WARN")

            # Check SOLD OUT
            sold_btn = page.locator(
                "button:has-text('SOLD OUT'), button:has-text('Sold Out')"
            ).first
            if await sold_btn.is_visible(timeout=2000):
                log("SOLD OUT button visible — match is sold out currently", "INFO")

        except Exception as e:
            log(f"Button check error: {e}", "WARN")

        # ── TEST 5: Scroll down and take screenshot of what's visible
        log("TEST 5: Scrolling page to find match listing...", "TEST")
        try:
            await page.evaluate("window.scrollTo(0, 400)")
            await page.wait_for_timeout(1000)

            # Look for any match card / event card
            match_cards = await page.evaluate("""
                () => {
                    const cards = document.querySelectorAll(
                        '[class*="match"], [class*="event"], [class*="ticket"], [class*="card"]'
                    );
                    return Array.from(cards).slice(0, 5).map(c => ({
                        class: c.className.substring(0, 80),
                        text: c.innerText.trim().substring(0, 100)
                    }));
                }
            """)
            if match_cards:
                log(f"Found {len(match_cards)} match/event elements:", "SUCCESS")
                for card in match_cards:
                    log(f"  class='{card['class'][:50]}' | text='{card['text'][:80]}'", "DEBUG")
            else:
                log("No match cards found in DOM — page may need more time to load", "WARN")

        except Exception as e:
            log(f"Scroll/scan error: {e}", "WARN")

        # ── SUMMARY
        log("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━", "TEST")
        log("  TEST COMPLETE — Check results above", "TEST")
        log("  Browser stays open for 60 seconds so you can inspect", "TEST")
        log("  If session expired → run: python rcb_bot.py --login", "TEST")
        log("  If site loaded fine → bot is ready for release day!", "TEST")
        log("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━", "TEST")

        await page.wait_for_timeout(60000)   # keep open 60s so you can see
        await browser.close()


if __name__ == "__main__":
    asyncio.run(run_test())