"""
╔══════════════════════════════════════════════════════════════════╗
║      RCB TICKET BOT  v11.0  — BATTLE HARDENED                  ║
║      Built for 1 lakh concurrent users + Cloudflare surge      ║
║                                                                  ║
║  STEP 1 → python rcb_bot.py --login                            ║
║  STEP 2 → python rcb_bot.py --book                             ║
╚══════════════════════════════════════════════════════════════════╝
"""

import asyncio
import os, sys, time, argparse, random
from datetime import datetime
from playwright.async_api import async_playwright, TimeoutError as PWTimeout

# ══════════════════════════════════════════════════════
#  ✏️  EDIT BEFORE EVERY MATCH
# ══════════════════════════════════════════════════════
CONFIG = {
    "mobile":          "8197844926",
    "release_time":    "2026-03-29 10:00:00",
    "stands": [
        "BOAT C STAND",
        "E STAND",
        "PUMA SHANTA RANGASWAMY B STAND",
        "SUN PHARMA GRAND TERRACE",
        "CONFIRMTKT D CORPORATE",
        "NOTHING (R) PLATINUM LOUNGE",
    ],
    "ticket_qty":      2,
    "card_number":     "4111111111111111",
    "card_expiry":     "12/26",
    "card_cvv":        "123",
    "session_file":    "rcb_session.json",
    "standby_seconds": 60,
    "poll_interval":   0.4,
}

TICKET_URL = "https://shop.royalchallengers.com/ticket"
LOGIN_URL  = "https://shop.royalchallengers.com/login"

# ══════════════════════════════════════════════════════
#  LOGGER
# ══════════════════════════════════════════════════════
def log(msg, level="INFO"):
    ts = datetime.now().strftime("%H:%M:%S.%f")[:-3]
    icons = {"INFO":"ℹ️ ","SUCCESS":"✅","WARN":"⚠️ ","ERROR":"❌","WAIT":"⏳","ACTION":"🚀","DEBUG":"🔍"}
    print(f"[{ts}] {icons.get(level,'•')}  {msg}", flush=True)

# ══════════════════════════════════════════════════════
#  SMART CLOUDFLARE BYPASS
#  Handles: blank page, challenge, slow load, crash
#  Strategy: multiple attempts with increasing wait
# ══════════════════════════════════════════════════════
async def _load_page_smart(page, url, timeout_ms=30000, max_attempts=5):
    """
    Battle-hardened page loader.
    Handles Cloudflare challenge, blank pages, crashes, slow loads.
    Returns True when real page content is confirmed loaded.
    """
    for attempt in range(1, max_attempts + 1):
        try:
            log(f"Loading page (attempt {attempt}/{max_attempts})...", "ACTION")

            # Use different wait strategies each attempt
            wait_strategy = ["domcontentloaded", "load", "domcontentloaded", "commit", "domcontentloaded"]
            strategy = wait_strategy[(attempt - 1) % len(wait_strategy)]

            await page.goto(url, wait_until=strategy, timeout=timeout_ms)

            # Wait for Cloudflare to clear — up to 15 seconds
            loaded = await _wait_for_real_content(page, timeout_ms=15000)
            if loaded:
                return True

            # Blank/challenge page — try scrolling to trigger JS
            log(f"Attempt {attempt}: Triggering JS with scroll...", "WAIT")
            await page.evaluate("window.scrollTo(0, 100)")
            await page.wait_for_timeout(2000)

            # Check again
            if await _wait_for_real_content(page, timeout_ms=5000):
                return True

            # Still blank — reload
            log(f"Attempt {attempt}: Still blank, reloading...", "WAIT")
            await page.reload(wait_until="domcontentloaded", timeout=15000)
            await page.wait_for_timeout(1000 * attempt)  # increasing backoff

        except PWTimeout:
            log(f"Attempt {attempt}: Timeout — retrying...", "WARN")
            await page.wait_for_timeout(2000 * attempt)
        except Exception as e:
            log(f"Attempt {attempt}: Error ({e}) — retrying...", "WARN")
            await page.wait_for_timeout(2000 * attempt)

    log("All load attempts failed — continuing anyway.", "WARN")
    return False


async def _wait_for_real_content(page, timeout_ms=15000):
    """
    Checks if the real RCB page has loaded (not a blank/CF challenge page).
    Returns True when confident real content is present.
    """
    start = time.time()
    while (time.time() - start) * 1000 < timeout_ms:
        try:
            title = await page.title()
            body  = await page.evaluate("""
                () => ({
                    text: document.body?.innerText?.trim() || '',
                    hasNav: !!document.querySelector('nav, header, [class*="nav"], [class*="header"]'),
                    hasTicket: !!document.querySelector('[class*="ticket"], [class*="Ticket"]'),
                    url: window.location.href
                })
            """)

            text_len  = len(body.get("text", ""))
            has_nav   = body.get("hasNav", False)
            has_rcb   = "Royal Challengers" in title
            has_cf    = "cloudflare" in title.lower() or "just a moment" in title.lower()

            if has_cf:
                log("Cloudflare challenge active — waiting...", "WAIT")
                await page.wait_for_timeout(1500)
                continue

            if has_rcb or (has_nav and text_len > 300):
                log(f"Page confirmed: '{title}' ({text_len} chars)", "SUCCESS")
                return True

            # Still loading
            await page.wait_for_timeout(800)

        except Exception:
            await page.wait_for_timeout(800)

    return False


# ══════════════════════════════════════════════════════
#  BROWSER FACTORY — Max stealth + stability
# ══════════════════════════════════════════════════════
async def _make_context(playwright, storage_state=None):
    # Randomize viewport slightly — looks more human
    w = random.randint(1280, 1440)
    h = random.randint(750, 820)

    try:
        browser = await playwright.chromium.launch(
            headless=False,
            channel="chrome",
            slow_mo=40,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
                "--disable-dev-shm-usage",
                "--start-maximized",
                "--disable-infobars",
                "--disable-extensions",
                "--disable-popup-blocking",
                "--no-first-run",
                "--no-default-browser-check",
                "--disable-background-timer-throttling",
                "--disable-backgrounding-occluded-windows",
                "--disable-renderer-backgrounding",
            ]
        )
        log("Launched with real Chrome.", "SUCCESS")
    except Exception:
        log("Falling back to Chromium...", "WARN")
        browser = await playwright.chromium.launch(
            headless=False,
            slow_mo=40,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
                "--disable-dev-shm-usage",
                "--start-maximized",
            ]
        )

    ctx_opts = dict(
        viewport={"width": w, "height": h},
        user_agent=(
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/122.0.0.0 Safari/537.36"
        ),
        java_script_enabled=True,
        locale="en-IN",
        timezone_id="Asia/Kolkata",
        permissions=["notifications"],
        # Extra HTTP headers to look like real browser
        extra_http_headers={
            "Accept-Language": "en-IN,en-US;q=0.9,en;q=0.8",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "DNT": "1",
        }
    )
    if storage_state and os.path.exists(storage_state):
        ctx_opts["storage_state"] = storage_state

    context = await browser.new_context(**ctx_opts)

    # Comprehensive stealth script
    await context.add_init_script("""
        Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
        Object.defineProperty(navigator, 'plugins',   {get: () => [1,2,3,4,5]});
        Object.defineProperty(navigator, 'languages', {get: () => ['en-IN','en-US','en']});
        Object.defineProperty(navigator, 'platform',  {get: () => 'Win32'});
        Object.defineProperty(navigator, 'hardwareConcurrency', {get: () => 8});
        Object.defineProperty(navigator, 'deviceMemory', {get: () => 8});
        window.chrome = {runtime:{},loadTimes:function(){},csi:function(){},app:{}};
        delete window.cdc_adoQpoasnfa76pfcZLmcfl_Array;
        delete window.cdc_adoQpoasnfa76pfcZLmcfl_Promise;
        delete window.cdc_adoQpoasnfa76pfcZLmcfl_Symbol;
        window.Notification = {permission: 'default'};
        const origQuery = window.navigator.permissions.query;
        window.navigator.permissions.query = (p) =>
            p.name === 'notifications'
                ? Promise.resolve({state: 'prompt', onchange: null})
                : origQuery(p);
    """)

    return browser, context


# ══════════════════════════════════════════════════════
#  STEP 1 — LOGIN
# ══════════════════════════════════════════════════════
async def login_and_save_session():
    log("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━", "INFO")
    log("  LOGIN MODE", "INFO")
    log(f"  Mobile: {CONFIG['mobile']}", "INFO")
    log("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━", "INFO")

    async with async_playwright() as p:
        browser, context = await _make_context(p)
        page = await context.new_page()

        log("Opening RCB login page...", "ACTION")
        await _load_page_smart(page, LOGIN_URL, timeout_ms=30000, max_attempts=5)
        await page.wait_for_timeout(1500)

        # Fill mobile number
        log("Looking for mobile input...", "WAIT")
        mobile_input = None
        for sel in [
            "input[placeholder*='Mobile']",
            "input[placeholder*='mobile']",
            "input[placeholder*='Phone']",
            "input[type='tel']",
            "input[type='number']",
            "input[inputmode='numeric']",
        ]:
            try:
                inp = page.locator(sel).first
                if await inp.is_visible(timeout=4000):
                    mobile_input = inp
                    log(f"Mobile input found: {sel}", "SUCCESS")
                    break
            except Exception:
                continue

        if mobile_input:
            await mobile_input.click()
            await page.wait_for_timeout(300)
            await page.keyboard.press("Control+a")
            await page.keyboard.press("Delete")
            await page.wait_for_timeout(200)
            for digit in CONFIG["mobile"]:
                await page.keyboard.type(digit, delay=100)
            await page.wait_for_timeout(400)
            entered = await mobile_input.input_value()
            log(f"Mobile entered: '{entered}'", "SUCCESS" if entered == CONFIG["mobile"] else "WARN")
        else:
            log("Mobile input not found — type it manually!", "WARN")

        # Click Continue
        for text in ["Continue", "CONTINUE", "Send OTP", "GET OTP"]:
            try:
                btn = page.locator(f"button:has-text('{text}'), button[type='submit']").first
                if await btn.is_visible(timeout=2000):
                    await btn.click()
                    log("Clicked Continue.", "SUCCESS")
                    break
            except Exception:
                continue

        log("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━", "WARN")
        log("  OTP sent! TYPE IT IN THE BROWSER NOW", "WARN")
        log("  Waiting up to 3 minutes...", "WARN")
        log("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━", "WARN")

        try:
            await page.wait_for_url(
                lambda url: "/login" not in url and "/auth" not in url,
                timeout=180000
            )
            await page.wait_for_timeout(2000)
            log("Login complete!", "SUCCESS")
        except PWTimeout:
            log("Timeout — saving session anyway.", "WARN")

        await context.storage_state(path=CONFIG["session_file"])
        log(f"Session saved → '{CONFIG['session_file']}'", "SUCCESS")
        await page.wait_for_timeout(5000)
        await browser.close()
        log("Browser closed. Login done!", "SUCCESS")


# ══════════════════════════════════════════════════════
#  STEP 2 — AUTO BOOK
# ══════════════════════════════════════════════════════
async def auto_book():
    if not os.path.exists(CONFIG["session_file"]):
        log("No session file! Run: python rcb_bot.py --login", "ERROR")
        sys.exit(1)

    log("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━", "INFO")
    log("  RCB BOT v11.0 — BATTLE HARDENED", "INFO")
    log(f"  Release : {CONFIG['release_time']}", "INFO")
    log(f"  Stands  : {CONFIG['stands']}", "INFO")
    log("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━", "INFO")

    _wait_until_near_release()

    async with async_playwright() as p:
        browser, context = await _make_context(p, storage_state=CONFIG["session_file"])
        main_page = await context.new_page()

        # PHASE 1 — Load ticket page with full retry logic
        log("Loading ticket page...", "ACTION")
        await _load_page_smart(main_page, TICKET_URL, timeout_ms=30000, max_attempts=8)
        await main_page.wait_for_timeout(800)

        # PHASE 2 — Poll for BUY TICKETS
        match_url = await _poll_for_buy_tickets(main_page)
        if not match_url:
            log("BUY TICKETS never appeared. Exiting.", "ERROR")
            await browser.close()
            return

        log(f"Match URL: {match_url}", "DEBUG")
        await main_page.close()

        # PHASE 3 — Load category page with retry
        booking_page = await context.new_page()
        await _load_page_smart(booking_page, match_url, timeout_ms=20000, max_attempts=5)
        await booking_page.wait_for_timeout(800)

        # PHASE 4 — Dismiss popup
        await _dismiss_popup(booking_page)

        # PHASE 5 — Select stand
        stand_clicked = await _select_stand(booking_page)
        if not stand_clicked:
            log("No stand clicked. Exiting.", "ERROR")
            await browser.close()
            return

        # PHASE 6 — Select seats
        await _select_seats(booking_page)

        # PHASE 7 — Parking page
        await _handle_parking(booking_page)

        # PHASE 8 — Payment
        await _handle_payment(booking_page)

        log("🎉 BOOKING SUBMITTED!", "SUCCESS")
        log("👉 Enter bank OTP in browser if asked.", "WARN")
        log("Browser stays open 10 minutes.", "INFO")
        await booking_page.wait_for_timeout(600000)
        await browser.close()


# ══════════════════════════════════════════════════════
#  WAIT UNTIL RELEASE
# ══════════════════════════════════════════════════════
def _wait_until_near_release():
    release = datetime.strptime(CONFIG["release_time"], "%Y-%m-%d %H:%M:%S")
    log(f"Waiting for release: {release}", "WAIT")
    while True:
        diff = (release - datetime.now()).total_seconds()
        if diff <= 0:
            log("🚀 Release time! Booking now...", "SUCCESS")
            break
        elif diff <= CONFIG["standby_seconds"]:
            log(f"T-{diff:.1f}s — STANDING BY...", "WAIT")
            time.sleep(0.3)
        elif diff <= 300:
            log(f"T-{diff:.0f}s — waiting...", "WAIT")
            time.sleep(5)
        else:
            log(f"T-{diff/60:.1f} min to release...", "WAIT")
            time.sleep(20)


# ══════════════════════════════════════════════════════
#  POLL FOR BUY TICKETS
#  Only exact "BUY TICKETS" text — never BUY NOW
#  Handles: page crash, blank page, wrong page
# ══════════════════════════════════════════════════════
async def _poll_for_buy_tickets(page) -> str | None:
    log("Polling for BUY TICKETS every 0.4s...", "WAIT")
    attempt = 0
    consecutive_errors = 0

    while True:
        attempt += 1

        # Every 10 attempts — verify we're on ticket page
        if attempt % 10 == 0:
            cur = page.url
            if "/merchandise" in cur or "/ticket" not in cur:
                log("Wrong page — navigating back to ticket page...", "WARN")
                await _load_page_smart(page, TICKET_URL, timeout_ms=15000, max_attempts=3)
                await page.wait_for_timeout(400)

        try:
            # PRIMARY — exact "BUY TICKETS" on chakra button
            btn = page.locator(
                "button.chakra-button:not([disabled]):not([aria-disabled='true'])"
                ":has-text('BUY TICKETS')"
            ).first
            if await btn.is_visible(timeout=350):
                txt = (await btn.inner_text()).strip().upper()
                if txt == "BUY TICKETS":
                    log(f"✅ BUY TICKETS LIVE! Attempt #{attempt}", "SUCCESS")
                    await btn.click()
                    await page.wait_for_timeout(1500)
                    if "/merchandise" not in page.url and "/ticket" in page.url:
                        return page.url
                    else:
                        log("Wrong destination — navigating back...", "WARN")
                        await _load_page_smart(page, TICKET_URL, timeout_ms=15000, max_attempts=3)
                        continue
            consecutive_errors = 0

        except Exception:
            consecutive_errors += 1
            # After 5 consecutive errors — page may have crashed, reload it
            if consecutive_errors >= 5:
                log(f"5 consecutive errors — reloading ticket page...", "WARN")
                await _load_page_smart(page, TICKET_URL, timeout_ms=20000, max_attempts=3)
                consecutive_errors = 0
                await page.wait_for_timeout(500)
                continue

        # Fallback — plain button check (exact text only)
        try:
            btn2 = page.locator("button:not([disabled]):has-text('BUY TICKETS')").first
            if await btn2.is_visible(timeout=200):
                txt2 = (await btn2.inner_text()).strip().upper()
                if txt2 == "BUY TICKETS":
                    log(f"✅ BUY TICKETS (fallback)! Attempt #{attempt}", "SUCCESS")
                    await btn2.click()
                    await page.wait_for_timeout(1500)
                    if "/merchandise" not in page.url:
                        return page.url
        except Exception:
            pass

        # Status log every 20 attempts
        if attempt % 20 == 0:
            try:
                body = await page.evaluate("document.body?.innerText || ''")
                if "Tickets not available" in body:
                    log(f"#{attempt} — No match listed yet. Polling...", "WAIT")
                elif "SOLD OUT" in body.upper():
                    log(f"#{attempt} — Showing SOLD OUT. Polling...", "WAIT")
                elif len(body.strip()) < 100:
                    log(f"#{attempt} — Page looks blank — reloading...", "WARN")
                    await _load_page_smart(page, TICKET_URL, timeout_ms=15000, max_attempts=3)
                else:
                    log(f"#{attempt} — BUY TICKETS not live yet...", "WAIT")
            except Exception:
                log(f"#{attempt} — polling...", "WAIT")

        # Reload every 8 attempts for fresh data
        if attempt % 8 == 0:
            try:
                await page.reload(wait_until="domcontentloaded", timeout=12000)
                await _wait_for_real_content(page, timeout_ms=5000)
                await page.wait_for_timeout(300)
            except Exception:
                await _load_page_smart(page, TICKET_URL, timeout_ms=15000, max_attempts=2)
        else:
            await page.wait_for_timeout(int(CONFIG["poll_interval"] * 1000))


# ══════════════════════════════════════════════════════
#  DISMISS POPUP
# ══════════════════════════════════════════════════════
async def _dismiss_popup(page):
    log("Checking for popup...", "ACTION")
    await page.wait_for_timeout(800)
    popup_sels = [
        "[role='alertdialog'] button:has-text('Continue')",
        "[role='dialog'] button:has-text('Continue')",
        "[class*='modal'] button:has-text('Continue')",
        "[class*='chakra-modal'] button:has-text('Continue')",
        "div:has-text('Important Information') button:has-text('Continue')",
        "button.chakra-button:has-text('Continue')",
        "button:has-text('Continue')",
    ]
    for sel in popup_sels:
        try:
            btn = page.locator(sel).first
            if await btn.is_visible(timeout=2000):
                await btn.click()
                log(f"Popup dismissed.", "SUCCESS")
                await page.wait_for_timeout(1000)
                return True
        except Exception:
            continue
    log("No popup.", "INFO")
    return False


# ══════════════════════════════════════════════════════
#  SELECT STAND
#  Scans page for available stands, picks by priority
# ══════════════════════════════════════════════════════
async def _select_stand(page) -> bool:
    log("Scanning for stands...", "ACTION")
    await page.wait_for_timeout(600)

    try:
        visible_stands = await page.evaluate("""
            () => {
                const results = [];
                const seen = new Set();
                const els = document.querySelectorAll('div, p, span, button, li');
                for (const el of els) {
                    const txt = (el.innerText || '').trim();
                    if (
                        txt.length > 4 && txt.length < 100 &&
                        !txt.includes('\\n') && !seen.has(txt) &&
                        (txt.includes('STAND') || txt.includes('TERRACE') ||
                         txt.includes('LOUNGE') || txt.includes('CORPORATE') ||
                         txt.includes('BLOCK') || txt.includes('PAVILION') ||
                         txt.includes('ANNEX') || txt === txt.toUpperCase())
                    ) {
                        seen.add(txt);
                        results.push({ text: txt, tag: el.tagName });
                    }
                }
                return results;
            }
        """)
        log(f"Found {len(visible_stands)} stand candidates.", "DEBUG")
        for s in visible_stands:
            log(f"  '{s['text']}'", "DEBUG")
    except Exception as e:
        log(f"Stand scan error: {e}", "WARN")
        visible_stands = []

    # Match by priority
    for preferred in CONFIG["stands"]:
        pu = preferred.upper()
        for stand in visible_stands:
            su = stand["text"].upper()
            if pu in su or su in pu:
                log(f"Matched: '{stand['text']}'", "SUCCESS")
                if await _click_text(page, stand["text"]):
                    return True

    # Fallback: click first visible stand
    if visible_stands:
        first = visible_stands[0]["text"]
        log(f"No priority match — clicking first: '{first}'", "WARN")
        if await _click_text(page, first):
            return True

    log("No stand found!", "ERROR")
    return False


async def _click_text(page, text: str) -> bool:
    # Method 1: exact text
    try:
        el = page.get_by_text(text, exact=True).first
        if await el.is_visible(timeout=2000):
            await el.click()
            await page.wait_for_timeout(600)
            return True
    except Exception:
        pass

    # Method 2: partial first word
    try:
        kw = text.split()[0]
        el = page.get_by_text(kw, exact=False).first
        if await el.is_visible(timeout=1500):
            await el.click()
            await page.wait_for_timeout(600)
            return True
    except Exception:
        pass

    # Method 3: JS click
    try:
        safe = text.replace("'", "\\'")
        clicked = await page.evaluate(f"""
            () => {{
                const els = document.querySelectorAll('div,p,span,button,li,td');
                for (const el of els) {{
                    if ((el.innerText||'').trim() === '{safe}') {{ el.click(); return true; }}
                }}
                const kw = '{safe}'.split(' ')[0];
                for (const el of els) {{
                    if ((el.innerText||'').trim().includes(kw)) {{ el.click(); return true; }}
                }}
                return false;
            }}
        """)
        if clicked:
            await page.wait_for_timeout(600)
            return True
    except Exception:
        pass

    return False


# ══════════════════════════════════════════════════════
#  SELECT SEATS
#  Confirmed: white = available, grey = not available
#  Waits 40s for manual if auto fails
# ══════════════════════════════════════════════════════
async def _select_seats(page):
    log("Waiting for seat grid...", "ACTION")
    await page.wait_for_timeout(2500)

    try:
        body = await page.evaluate("document.body.innerText")
        if "maximum of 2 seats" not in body and "Available" not in body:
            log("No seat grid — skipping.", "INFO")
            return
        log("Seat grid confirmed.", "SUCCESS")
    except Exception:
        pass

    # Debug: print seat sample
    try:
        debug = await page.evaluate("""
            () => {
                const els = Array.from(document.querySelectorAll('div,span,button'));
                const seats = els.filter(el => {
                    const txt = (el.innerText||'').trim();
                    if (!txt || isNaN(txt) || txt.length > 3) return false;
                    const n = parseInt(txt);
                    if (n < 1 || n > 60) return false;
                    const r = el.getBoundingClientRect();
                    return r.width >= 8 && r.width <= 50;
                });
                return seats.slice(0, 3).map(el => {
                    const s = window.getComputedStyle(el);
                    return { text: el.innerText.trim(), bg: s.backgroundColor, cls: el.className.substring(0,50) };
                });
            }
        """)
        for s in debug:
            log(f"  Seat '{s['text']}' bg='{s['bg']}'", "DEBUG")
    except Exception:
        pass

    seats_clicked = 0

    # JS method — detect white vs grey by RGB
    js_code = """
        () => new Promise(resolve => {
            const qty = QTY;
            let clicked = 0;
            const allEls = Array.from(document.querySelectorAll('div,span,button'));
            const available = allEls.filter(el => {
                const txt = (el.innerText || '').trim();
                if (!txt || isNaN(txt) || txt.length > 3) return false;
                const n = parseInt(txt);
                if (n < 1 || n > 60) return false;
                const cls = (el.className || '').toLowerCase();
                if (cls.includes('unavail') || cls.includes('booked') ||
                    cls.includes('disabled') || cls.includes('sold') ||
                    cls.includes('grey') || cls.includes('gray')) return false;
                if (el.getAttribute('disabled') !== null) return false;
                if (el.getAttribute('aria-disabled') === 'true') return false;
                const rect = el.getBoundingClientRect();
                if (rect.width < 8 || rect.height < 8) return false;
                if (rect.width > 50 || rect.height > 50) return false;
                const bg = window.getComputedStyle(el).backgroundColor;
                const nums = bg.replace(/[^0-9,]/g, '').split(',');
                if (nums.length >= 3) {
                    const r = +nums[0], g = +nums[1], b = +nums[2];
                    if (Math.abs(r-g) < 20 && Math.abs(g-b) < 20 && r > 130 && r < 235) return false;
                }
                return true;
            });
            console.log('[BOT] Available seats:', available.length);
            const clickNext = (i) => {
                if (i >= available.length || clicked >= qty) { resolve(clicked); return; }
                try {
                    available[i].scrollIntoView({behavior:'instant', block:'center'});
                    available[i].click();
                    clicked++;
                } catch(e) {}
                setTimeout(() => clickNext(i+1), 500);
            };
            clickNext(0);
        })
    """.replace("QTY", str(CONFIG["ticket_qty"]))

    try:
        seats_clicked = await page.evaluate(js_code)
        log(f"JS selected {seats_clicked}/{CONFIG['ticket_qty']} seats.",
            "SUCCESS" if seats_clicked >= CONFIG["ticket_qty"] else "WARN")
    except Exception as e:
        log(f"JS seat method error: {e}", "WARN")

    # CSS fallback
    if seats_clicked < CONFIG["ticket_qty"]:
        for sel in [
            "[data-status='available']", "[data-status='open']",
            "[data-booked='false']",     "[data-available='true']",
            "[class*='seatAvail']",      "[class*='seat-avail']",
            "[class*='availSeat']",      "[class*='openSeat']",
            "rect[class*='available']",  "circle[class*='available']",
        ]:
            if seats_clicked >= CONFIG["ticket_qty"]:
                break
            try:
                els = page.locator(sel)
                count = await els.count()
                if count == 0:
                    continue
                needed = CONFIG["ticket_qty"] - seats_clicked
                for i in range(min(count, needed)):
                    try:
                        s = els.nth(i)
                        if await s.is_visible(timeout=600):
                            await s.scroll_into_view_if_needed()
                            await s.click()
                            seats_clicked += 1
                            await page.wait_for_timeout(500)
                    except Exception:
                        continue
            except Exception:
                continue

    # Result
    if seats_clicked >= CONFIG["ticket_qty"]:
        log(f"All {CONFIG['ticket_qty']} seats selected!", "SUCCESS")
        await page.wait_for_timeout(800)
        # Click Proceed
        for sel in [
            "button:not([disabled]):has-text('Proceed')",
            "button:not([disabled]):has-text('PROCEED')",
            "[class*='proceed']",
        ]:
            try:
                btn = page.locator(sel).first
                if await btn.is_visible(timeout=2000):
                    await btn.click()
                    log("Proceed clicked.", "SUCCESS")
                    await page.wait_for_timeout(2000)
                    return
            except Exception:
                continue
    else:
        log("Auto seat failed — click 2 WHITE seats + Proceed manually!", "WARN")
        log("Waiting 40 seconds...", "WARN")
        await page.wait_for_timeout(40000)


# ══════════════════════════════════════════════════════
#  PARKING PAGE
#  Selects Free Metro Ticket → Continue
# ══════════════════════════════════════════════════════
async def _handle_parking(page):
    log("Checking for parking page...", "ACTION")
    await page.wait_for_timeout(1500)
    try:
        body = await page.evaluate("document.body.innerText")
        if "Metro" not in body and "Parking" not in body:
            log("No parking page.", "INFO")
            return
        log("Parking page — selecting Free Metro Ticket...", "SUCCESS")
        await page.evaluate("""
            () => {
                const radios = document.querySelectorAll('input[type=radio]');
                if (radios.length > 0) { radios[0].click(); radios[0].checked = true; }
                for (const lbl of document.querySelectorAll('label')) {
                    if ((lbl.innerText||'').includes('Free Metro')) { lbl.click(); break; }
                }
            }
        """)
        await page.wait_for_timeout(700)
        for text in ["Continue", "CONTINUE"]:
            try:
                btn = page.locator(f"button:not([disabled]):has-text('{text}')").first
                if await btn.is_visible(timeout=2000):
                    await btn.click()
                    log("Parking Continue clicked.", "SUCCESS")
                    await page.wait_for_timeout(2000)
                    return
            except Exception:
                continue
    except Exception as e:
        log(f"Parking error: {e}", "WARN")


# ══════════════════════════════════════════════════════
#  PAYMENT
#  Auto-fills card → clicks PAY NOW
#  Bank OTP always manual
# ══════════════════════════════════════════════════════
async def _handle_payment(page):
    log("Payment page — filling card...", "ACTION")
    await page.wait_for_timeout(2000)

    async def fill_field(selectors, value, name):
        for sel in selectors:
            try:
                inp = page.locator(sel).first
                if await inp.is_visible(timeout=1000):
                    await inp.click()
                    await inp.fill(value)
                    log(f"{name} filled.", "SUCCESS")
                    return True
            except Exception:
                continue
        for frame in page.frames:
            if frame == page.main_frame:
                continue
            for sel in selectors:
                try:
                    inp = frame.locator(sel).first
                    if await inp.is_visible(timeout=800):
                        await inp.fill(value)
                        log(f"{name} filled (iframe).", "SUCCESS")
                        return True
                except Exception:
                    continue
        log(f"{name} not found — enter manually!", "WARN")
        return False

    await fill_field([
        "input[placeholder*='Card Number']", "input[placeholder*='card number']",
        "input[placeholder*='1234']",        "input[autocomplete='cc-number']",
        "input[name*='cardnumber']",         "input[name*='cardNumber']",
        "input[id*='cardNumber']",           "input[id*='card-number']",
    ], CONFIG["card_number"], "Card number")
    await page.wait_for_timeout(300)

    await fill_field([
        "input[placeholder*='MM/YY']",   "input[placeholder*='MM / YY']",
        "input[placeholder*='Expiry']",  "input[placeholder*='expiry']",
        "input[autocomplete='cc-exp']",  "input[name*='expir']",
        "input[id*='expiry']",
    ], CONFIG["card_expiry"], "Expiry")
    await page.wait_for_timeout(300)

    await fill_field([
        "input[placeholder*='CVV']",     "input[placeholder*='CVC']",
        "input[placeholder*='Security']","input[autocomplete='cc-csc']",
        "input[name*='cvv']",            "input[name*='cvc']",
        "input[id*='cvv']",              "input[maxlength='3']",
    ], CONFIG["card_cvv"], "CVV")
    await page.wait_for_timeout(500)

    paid = False
    for text in ["PAY NOW", "Pay Now", "PAY", "Pay",
                 "Confirm & Pay", "Proceed to Pay", "Make Payment", "Place Order"]:
        try:
            btn = page.locator(
                f"button:not([disabled]):has-text('{text}'), a:has-text('{text}')"
            ).first
            if await btn.is_visible(timeout=1500):
                await btn.click()
                log("PAY NOW clicked!", "SUCCESS")
                paid = True
                break
        except Exception:
            continue

    if paid:
        log("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━", "WARN")
        log("  💳 PAYMENT SUBMITTED!", "WARN")
        log("  👉 ENTER BANK OTP IN BROWSER NOW", "WARN")
        log("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━", "WARN")
    else:
        log("PAY NOW not found — click manually!", "WARN")


# ══════════════════════════════════════════════════════
#  ENTRY POINT
# ══════════════════════════════════════════════════════
def main():
    parser = argparse.ArgumentParser(description="RCB Ticket Bot v11.0 — Battle Hardened")
    parser.add_argument("--login", action="store_true", help="Login via OTP")
    parser.add_argument("--book",  action="store_true", help="Auto-book on release day")
    args = parser.parse_args()
    if args.login:
        asyncio.run(login_and_save_session())
    elif args.book:
        asyncio.run(auto_book())
    else:
        print(__doc__)
        parser.print_help()

if __name__ == "__main__":
    main()