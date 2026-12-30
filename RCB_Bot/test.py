"""
╔══════════════════════════════════════════════════════════════════╗
║         RCB TICKET AUTO-BOOKING BOT  v4.0  (FINAL + TESTED)     ║
║         shop.royalchallengers.com  (Chakra UI / Ticketgenie)    ║
║                                                                  ║
║  STEP 1 → python rcb_bot.py --login   (1-2 hrs before release)  ║
║  STEP 2 → python rcb_bot.py --book    (on release day)          ║
╚══════════════════════════════════════════════════════════════════╝

CONFIRMED FROM LIVE SITE (tested 26 Mar 2026):
  - Framework     : Chakra UI
  - Sold Out btn  : class='chakra-button css-1gvkmhx'
  - BUY TICKETS   : same chakra-button pattern, text changes when live
  - Login icon    : chakra-button chakra-menu__menu-button css-19yl41r
  - Session valid : confirmed working

INSTALL:
  pip install playwright
  python -m playwright install chromium
"""

import asyncio
import os
import sys
import time
import argparse
from datetime import datetime
from playwright.async_api import async_playwright, TimeoutError as PWTimeout

# ════════════════════════════════════════════════════════
#   ✏️  EDIT THESE BEFORE EVERY MATCH
# ════════════════════════════════════════════════════════
CONFIG = {

    # Your registered mobile number WITHOUT +91
    "mobile": "8105659699",

    # ── Ticket release datetime — UPDATE THIS before each match
    # Format: "YYYY-MM-DD HH:MM:SS"
    "release_time": "2026-03-28 11:00:00",

    # ── Stands checked IN PARALLEL — books first one with available seats
    "stands": [
        "BOAT C STAND",
        "NOTHING(R) PLATINUM LOUNGE",
       
    ],

    # Always 2 (max per account)
    "ticket_qty": 2,

    # ── YOUR CARD DETAILS — filled automatically at payment
    "card_number": "4111111111111111",  # ← your actual card number
    "card_expiry": "12/26",             # ← MM/YY
    "card_cvv":    "123",               # ← 3-digit CVV

    # Session file (auto-created by --login)
    "session_file": "rcb_session.json",

    # Seconds before release to start polling aggressively
    "standby_seconds": 45,

    # Polling interval in seconds
    "poll_interval": 0.5,
}

TICKET_URL = "https://shop.royalchallengers.com/ticket"

# ════════════════════════════════════════════════════════
#   LOGGER
# ════════════════════════════════════════════════════════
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
    }
    print(f"[{ts}] {icons.get(level,'•')}  {msg}", flush=True)


# ════════════════════════════════════════════════════════
#   BROWSER FACTORY
#   headless=False MANDATORY — Cloudflare blocks headless
#   Chakra UI confirmed — no special JS needed
# ════════════════════════════════════════════════════════
async def _make_context(playwright, storage_state=None):
    browser = await playwright.chromium.launch(
        headless=False,
        slow_mo=50,
        args=[
            "--disable-blink-features=AutomationControlled",
            "--no-sandbox",
            "--disable-dev-shm-usage",
            "--start-maximized",
        ]
    )
    ctx_opts = dict(
        viewport={"width": 1280, "height": 800},
        user_agent=(
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/122.0.0.0 Safari/537.36"
        ),
        java_script_enabled=True,
    )
    if storage_state and os.path.exists(storage_state):
        ctx_opts["storage_state"] = storage_state

    context = await browser.new_context(**ctx_opts)
    await context.add_init_script(
        "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"
        "window.chrome = { runtime: {} };"
    )
    return browser, context


# ════════════════════════════════════════════════════════
#   STEP 1 — LOGIN & SAVE SESSION
# ════════════════════════════════════════════════════════
async def login_and_save_session():
    log("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━", "INFO")
    log("  LOGIN MODE", "INFO")
    log("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━", "INFO")

    async with async_playwright() as p:
        browser, context = await _make_context(p)
        page = await context.new_page()

        log("Opening RCB ticket page...", "ACTION")
        await page.goto(TICKET_URL, wait_until="domcontentloaded")
        await page.wait_for_timeout(3000)

        # ── Click user/login icon
        # CONFIRMED from test: class='chakra-button chakra-menu__menu-button css-19yl41r'
        login_selectors = [
            "button.css-19yl41r",
            "button[class*='css-19yl41r']",
            ".chakra-menu__menu-button.css-19yl41r",
            "button:has-text('Y')",                    # shows your initial when logged out too
            "[class*='chakra-menu__menu-button']",
        ]
        clicked = False
        for sel in login_selectors:
            try:
                el = page.locator(sel).first
                if await el.is_visible(timeout=2000):
                    await el.click()
                    log(f"Login icon clicked: {sel}", "SUCCESS")
                    clicked = True
                    break
            except Exception:
                continue

        if not clicked:
            log("Could not auto-click. Please click the login icon manually.", "WARN")
            input("Press ENTER after clicking login in browser...")

        await page.wait_for_timeout(2000)

        # ── Fill mobile number
        mobile_selectors = [
            "input[placeholder*='Mobile']",
            "input[placeholder*='mobile']",
            "input[placeholder*='Phone']",
            "input[type='tel']",
            "input[type='number']",
        ]
        filled = False
        for sel in mobile_selectors:
            try:
                inp = page.locator(sel).first
                if await inp.is_visible(timeout=3000):
                    await inp.click()
                    await inp.fill(CONFIG["mobile"])
                    log("Mobile number filled.", "SUCCESS")
                    filled = True
                    break
            except Exception:
                continue

        if not filled:
            log("Could not fill mobile. Type it manually in browser.", "WARN")

        await page.wait_for_timeout(400)

        # ── Click Continue (Chakra UI button)
        continue_selectors = [
            "button:has-text('Continue')",
            "button:has-text('CONTINUE')",
            "button:has-text('Send OTP')",
            "button:has-text('GET OTP')",
            "button[type='submit']",
        ]
        for sel in continue_selectors:
            try:
                btn = page.locator(sel).first
                if await btn.is_visible(timeout=1500):
                    await btn.click()
                    log(f"Clicked Continue.", "SUCCESS")
                    break
            except Exception:
                continue

        log("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━", "WARN")
        log("  OTP sent to your phone!", "WARN")
        log("  👉 TYPE THE OTP IN THE BROWSER NOW", "WARN")
        log("  Waiting up to 90 seconds...", "WARN")
        log("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━", "WARN")

        try:
            await page.wait_for_url(
                lambda url: "/auth" not in url,
                timeout=90000
            )
            log("Login successful — URL changed.", "SUCCESS")
        except PWTimeout:
            log("90s passed — saving session anyway.", "WARN")

        await page.wait_for_timeout(2000)
        await context.storage_state(path=CONFIG["session_file"])
        log(f"Session saved → '{CONFIG['session_file']}'", "SUCCESS")
        log("Close browser. Run --book on release day.", "SUCCESS")
        await page.wait_for_timeout(3000)
        await browser.close()


# ════════════════════════════════════════════════════════
#   STEP 2 — AUTO BOOK
# ════════════════════════════════════════════════════════
async def auto_book():
    if not os.path.exists(CONFIG["session_file"]):
        log("No session file! Run:  python rcb_bot.py --login", "ERROR")
        sys.exit(1)

    log("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━", "INFO")
    log("  RCB AUTO-BOOKING BOT v4.0 — TESTED & VERIFIED", "INFO")
    log(f"  Release : {CONFIG['release_time']}", "INFO")
    log(f"  Stands  : {CONFIG['stands']}", "INFO")
    log(f"  Tickets : {CONFIG['ticket_qty']} seats", "INFO")
    log("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━", "INFO")

    _wait_until_near_release()

    async with async_playwright() as p:
        browser, context = await _make_context(p, storage_state=CONFIG["session_file"])

        # ── PHASE 1: Open ticket page, poll for BUY TICKETS
        main_page = await context.new_page()
        log("Loading ticket page...", "ACTION")
        await main_page.goto(TICKET_URL, wait_until="domcontentloaded")
        await main_page.wait_for_timeout(2000)

        match_url = await _poll_for_buy_tickets(main_page)
        if not match_url:
            log("BUY TICKETS never appeared. Exiting.", "ERROR")
            await browser.close()
            return

        log(f"Match page: {match_url}", "DEBUG")
        await main_page.close()

        # ── PHASE 2: Check all stands in parallel
        winning_page = await _check_stands_parallel(context, match_url)
        if not winning_page:
            log("No stand available. Exiting.", "ERROR")
            await browser.close()
            return

        # ── PHASE 3: Click 2 seat squares on grid
        await _select_seats_on_grid(winning_page)

        # ── PHASE 4: Proceed to checkout
        await _proceed_to_checkout(winning_page)

        # ── PHASE 5: Fill card + pay
        await _handle_payment(winning_page)

        log("🎉 BOOKING SUBMITTED!", "SUCCESS")
        log("👉 Enter bank OTP in browser if asked.", "WARN")
        log("Keeping browser open 10 minutes...", "INFO")
        await winning_page.wait_for_timeout(600000)
        await browser.close()


# ════════════════════════════════════════════════════════
#   WAIT UNTIL NEAR RELEASE
# ════════════════════════════════════════════════════════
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
            log(f"T-{diff/60:.1f} min to release — sleeping 20s...", "WAIT")
            time.sleep(20)


# ════════════════════════════════════════════════════════
#   POLL FOR BUY TICKETS BUTTON
#
#   CONFIRMED from live site test:
#   - SOLD OUT = chakra-button css-1gvkmhx  (text: "SOLD OUT")
#   - BUY TICKETS = same chakra-button pattern (text changes when live)
#   - We watch for text change from SOLD OUT → BUY TICKETS
#   - Reload every 5 polls for fresh DOM
# ════════════════════════════════════════════════════════
async def _poll_for_buy_tickets(page) -> str | None:
    log("Polling for BUY TICKETS every 0.5s...", "WAIT")
    log("(Currently shows SOLD OUT — will change when tickets go live)", "INFO")
    attempt = 0

    while True:
        attempt += 1
        try:
            # PRIMARY — exact text match, chakra button, not disabled
            # This is the CONFIRMED button class from live test
            buy_btn = page.locator(
                "button.chakra-button:not([disabled]):not([aria-disabled='true'])"
                ":has-text('BUY TICKETS')"
            ).first

            if await buy_btn.is_visible(timeout=400):
                log(f"✅ BUY TICKETS LIVE! Attempt #{attempt} — clicking!", "SUCCESS")
                await buy_btn.click()
                await page.wait_for_timeout(1500)
                return page.url

        except Exception:
            pass

        # FALLBACK selectors
        fallback_selectors = [
            "button:not([disabled]):has-text('BUY TICKETS')",
            "button:not([disabled]):has-text('BUY NOW')",
            "button:not([disabled]):has-text('BOOK NOW')",
            # css class of the SOLD OUT button — same button becomes BUY TICKETS
            "button.css-1gvkmhx:not([disabled]):not(:has-text('SOLD OUT'))",
        ]
        clicked = False
        for sel in fallback_selectors:
            try:
                btn = page.locator(sel).first
                if await btn.is_visible(timeout=300):
                    btn_text = (await btn.inner_text()).strip().upper()
                    if "SOLD" not in btn_text:
                        log(f"✅ Found active button: '{btn_text}' — clicking!", "SUCCESS")
                        await btn.click()
                        await page.wait_for_timeout(1500)
                        return page.url
            except Exception:
                continue

        # Reload every 5 attempts
        if attempt % 5 == 0:
            log(f"Attempt #{attempt} — reloading...", "WAIT")
            try:
                await page.reload(wait_until="domcontentloaded")
                await page.wait_for_timeout(600)
            except Exception:
                pass
        else:
            await page.wait_for_timeout(int(CONFIG["poll_interval"] * 1000))


# ════════════════════════════════════════════════════════
#   PARALLEL STAND CHECKER
#   Opens all 5 stands simultaneously in separate tabs
#   First available stand wins — others closed immediately
#
#   Stand names confirmed visible on site stand map image
# ════════════════════════════════════════════════════════
async def _check_stands_parallel(context, match_url: str):
    log(f"Opening {len(CONFIG['stands'])} stand tabs IN PARALLEL...", "ACTION")
    winner = {"found": False, "stand": None, "page": None}
    lock = asyncio.Lock()

    async def check_one_stand(stand_name: str):
        page = await context.new_page()
        try:
            await page.goto(match_url, wait_until="domcontentloaded")
            await page.wait_for_timeout(1200)

            # Find stand element by text (Chakra UI renders text in spans inside buttons)
            stand_el = page.locator(f"text=/{stand_name}/i").first
            if not await stand_el.is_visible(timeout=4000):
                log(f"[{stand_name}] Not visible.", "WARN")
                await page.close()
                return

            # Check if parent/container has sold-out indicators
            parent_html = await stand_el.evaluate(
                "el => {"
                "  let p = el.closest('[class]') || el.parentElement;"
                "  return (p ? p.outerHTML : el.outerHTML).toLowerCase();"
                "}"
            )
            sold_keywords = [
                "sold out", "soldout", "sold-out",
                "unavailable", "not available",
                "aria-disabled=\"true\"",
                "disabled",
            ]
            if any(kw in parent_html for kw in sold_keywords):
                log(f"[{stand_name}] SOLD OUT — skipping.", "WARN")
                await page.close()
                return

            # Available! Claim win with lock
            async with lock:
                if not winner["found"]:
                    winner["found"] = True
                    winner["stand"] = stand_name
                    winner["page"] = page
                    log(f"🏆 WINNER: {stand_name} — clicking!", "SUCCESS")
                    await stand_el.click()
                    await page.wait_for_timeout(1000)
                else:
                    log(f"[{stand_name}] Another stand won already. Closing.", "DEBUG")
                    await page.close()

        except Exception as e:
            log(f"[{stand_name}] Error: {e}", "WARN")
            try:
                await page.close()
            except Exception:
                pass

    await asyncio.gather(
        *[check_one_stand(s) for s in CONFIG["stands"]],
        return_exceptions=True
    )

    if winner["found"]:
        log(f"Booked stand: {winner['stand']}", "SUCCESS")
        return winner["page"]

    log("No stand available!", "ERROR")
    return None


# ════════════════════════════════════════════════════════
#   SELECT 2 SEATS ON GRID
#   Ticketgenie seat map = clickable seat squares/rects
#   Available seats are NOT disabled/booked/sold
# ════════════════════════════════════════════════════════
async def _select_seats_on_grid(page):
    log(f"Selecting {CONFIG['ticket_qty']} seats on grid...", "ACTION")
    await page.wait_for_timeout(1500)

    # Seat map selectors for Ticketgenie/Chakra UI
    SEAT_SELECTORS = [
        # Chakra UI seat boxes — available state
        "[class*='seat']:not([class*='booked']):not([class*='disabled']):not([class*='sold']):not([class*='unavailable'])",
        "[class*='available']:not([class*='disabled'])",
        # SVG seat map elements
        "rect[fill]:not([class*='booked']):not([class*='disabled'])",
        "rect[class*='seat']",
        "circle[class*='seat']",
        # Data attributes
        "[data-status='available']",
        "[data-booked='false']",
        "[data-available='true']",
        # Generic clickable boxes in seat area
        "[class*='seatBox']:not([disabled])",
        "[class*='seat-box']:not([disabled])",
        "[class*='SeatBox']:not([disabled])",
    ]

    seats_clicked = 0
    for sel in SEAT_SELECTORS:
        if seats_clicked >= CONFIG["ticket_qty"]:
            break
        try:
            seats = page.locator(sel)
            count = await seats.count()
            if count == 0:
                continue

            log(f"Found {count} seats via: {sel}", "DEBUG")

            for i in range(min(count, CONFIG["ticket_qty"] - seats_clicked)):
                try:
                    seat = seats.nth(i)
                    if await seat.is_visible(timeout=800):
                        await seat.click()
                        seats_clicked += 1
                        log(f"Seat {seats_clicked}/{CONFIG['ticket_qty']} selected.", "SUCCESS")
                        await page.wait_for_timeout(300)
                except Exception:
                    continue

        except Exception as e:
            log(f"Selector '{sel}' failed: {e}", "DEBUG")
            continue

    if seats_clicked == CONFIG["ticket_qty"]:
        log(f"All {CONFIG['ticket_qty']} seats selected!", "SUCCESS")
    elif seats_clicked > 0:
        log(f"Selected {seats_clicked}/{CONFIG['ticket_qty']} seats — click remaining manually!", "WARN")
        await page.wait_for_timeout(15000)
    else:
        log("Could not auto-select seats — click 2 seats manually in browser!", "WARN")
        log("Waiting 20 seconds for manual selection...", "WARN")
        await page.wait_for_timeout(20000)


# ════════════════════════════════════════════════════════
#   PROCEED TO CHECKOUT
#   Chakra UI buttons — confirmed chakra-button class
# ════════════════════════════════════════════════════════
async def _proceed_to_checkout(page):
    log("Clicking Proceed / Checkout...", "ACTION")
    await page.wait_for_timeout(800)

    proceed_texts = [
        "Proceed", "PROCEED",
        "Continue", "CONTINUE",
        "Add to Cart", "ADD TO CART",
        "Checkout", "CHECKOUT",
        "Next", "NEXT",
        "Confirm", "CONFIRM",
        "Buy", "BUY",
    ]
    for text in proceed_texts:
        try:
            btn = page.locator(
                f"button.chakra-button:not([disabled]):has-text('{text}'), "
                f"button:not([disabled]):has-text('{text}')"
            ).first
            if await btn.is_visible(timeout=1200):
                await btn.click()
                log(f"Clicked '{text}'.", "SUCCESS")
                await page.wait_for_timeout(1500)
                return
        except Exception:
            continue

    log("Proceed button not found — check browser!", "WARN")


# ════════════════════════════════════════════════════════
#   PAYMENT — Auto-fill card details
#   Card Number + Expiry + CVV
#   Checks both direct inputs and iframes (payment gateways)
# ════════════════════════════════════════════════════════
async def _handle_payment(page):
    log("On payment page — filling card details...", "ACTION")
    await page.wait_for_timeout(2000)

    # Helper: try filling in main page + all iframes
    async def fill_field(selectors: list, value: str, field_name: str):
        # Try main page first
        for sel in selectors:
            try:
                inp = page.locator(sel).first
                if await inp.is_visible(timeout=1000):
                    await inp.click()
                    await inp.fill(value)
                    log(f"{field_name} filled.", "SUCCESS")
                    return True
            except Exception:
                continue

        # Try inside iframes (Razorpay, PayU, CCAvenue etc.)
        for frame in page.frames:
            if frame == page.main_frame:
                continue
            for sel in selectors:
                try:
                    inp = frame.locator(sel).first
                    if await inp.is_visible(timeout=800):
                        await inp.fill(value)
                        log(f"{field_name} filled (in iframe).", "SUCCESS")
                        return True
                except Exception:
                    continue

        log(f"{field_name} not found — enter manually!", "WARN")
        return False

    # ── Card Number
    await fill_field([
        "input[placeholder*='Card Number']",
        "input[placeholder*='card number']",
        "input[placeholder*='1234']",
        "input[autocomplete='cc-number']",
        "input[name*='cardnumber']",
        "input[name*='card_number']",
        "input[name*='cardNumber']",
        "input[id*='cardNumber']",
        "input[id*='card-number']",
        "input[data-testid*='card']",
    ], CONFIG["card_number"], "Card number")

    await page.wait_for_timeout(300)

    # ── Expiry
    await fill_field([
        "input[placeholder*='MM/YY']",
        "input[placeholder*='MM / YY']",
        "input[placeholder*='Expiry']",
        "input[placeholder*='expiry']",
        "input[placeholder*='Expiration']",
        "input[autocomplete='cc-exp']",
        "input[name*='expir']",
        "input[id*='expiry']",
        "input[id*='exp-']",
    ], CONFIG["card_expiry"], "Expiry")

    await page.wait_for_timeout(300)

    # ── CVV
    await fill_field([
        "input[placeholder*='CVV']",
        "input[placeholder*='CVC']",
        "input[placeholder*='Security']",
        "input[autocomplete='cc-csc']",
        "input[name*='cvv']",
        "input[name*='cvc']",
        "input[id*='cvv']",
        "input[id*='cvc']",
        "input[maxlength='3']",
        "input[maxlength='4']",
    ], CONFIG["card_cvv"], "CVV")

    await page.wait_for_timeout(500)

    # ── Click Pay button (Chakra UI)
    pay_texts = [
        "Pay Now", "PAY NOW",
        "Pay", "PAY",
        "Confirm & Pay", "CONFIRM & PAY",
        "Proceed to Pay", "PROCEED TO PAY",
        "Make Payment", "MAKE PAYMENT",
        "Place Order", "PLACE ORDER",
        "Confirm", "CONFIRM",
    ]
    paid = False
    for text in pay_texts:
        try:
            btn = page.locator(
                f"button.chakra-button:not([disabled]):has-text('{text}'), "
                f"button:not([disabled]):has-text('{text}')"
            ).first
            if await btn.is_visible(timeout=1200):
                await btn.click()
                log(f"Pay button clicked: '{text}'", "SUCCESS")
                paid = True
                break
        except Exception:
            continue

    if paid:
        log("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━", "WARN")
        log("  💳 PAYMENT SUBMITTED!", "WARN")
        log("  👉 IF BANK OTP APPEARS — ENTER IT NOW", "WARN")
        log("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━", "WARN")
    else:
        log("Pay button not found — complete payment manually in browser!", "WARN")


# ════════════════════════════════════════════════════════
#   ENTRY POINT
# ════════════════════════════════════════════════════════
def main():
    parser = argparse.ArgumentParser(
        description="RCB Ticket Auto-Booking Bot v4.0",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Steps:
  1. Edit CONFIG at top of file (mobile, release_time, card details)
  2. python rcb_bot.py --login    ← run 1-2 hrs before release
  3. python rcb_bot.py --book     ← run on release day
        """
    )
    parser.add_argument("--login", action="store_true",
                        help="Login via OTP and save session")
    parser.add_argument("--book",  action="store_true",
                        help="Auto-book tickets at release time")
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