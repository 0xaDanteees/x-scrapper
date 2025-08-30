import os
import json
import time
import re
import argparse
from pathlib import Path
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright, TimeoutError as PWTimeoutError
from logger import get_logger, log_json

STORAGE_PATH = Path("auth.json")

load_dotenv()

log = get_logger("x-scraper")

def ensure_logged_in(page) -> None:
    """Manual first-time login: 
    - open login flow and wait until the user completes login.
    - Persists session in caller via storage_state().
    """
    log.info("Navigating to login flow")
    page.goto("https://x.com/i/flow/login", timeout=60000, wait_until="domcontentloaded")
    # Show a visual note to guide manual login
    try:
        page.evaluate("""
            () => {
              const note = document.createElement('div');
              note.textContent = 'Complete login here (including 2FA). Return to terminal when you see Home.';
              note.style.cssText = 'position:fixed;z-index:999999;top:10px;left:10px;background:#222;color:#fff;padding:8px 12px;border-radius:6px;font:14px system-ui;';
              document.body.appendChild(note);
            }
        """)
    except Exception:
        pass
    try:
        # Wait up to 5 minutes for login to complete
        # Maybe I can make a long poll here ?? will check later...
        page.wait_for_selector("[data-testid='AppTabBar_Home_Link']", timeout=300000)
    except PWTimeoutError:
        log.warning("Login not detected after waiting; if you finished login, continue anyway or rerun.")
    else:
        log.info("Login detected, proceeding")

def scrape_profile(
    handle: str,
    headless: bool = True,
    max_count: int = 100,
    timeout_s: int = 300,
    idle_s: int = 10,
    scroll_wait_ms: int = 1200,
):
    with sync_playwright() as p:
        has_storage = STORAGE_PATH.exists()
        # first run: force headful for manual login
        headless_flag = headless if has_storage else False
        log_json(log, "info", "Launching Chromium", headless=headless_flag)
        browser = p.chromium.launch(headless=headless_flag, args=["--disable-blink-features=AutomationControlled"]) 
        context_args = dict(
            user_agent=(
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/118.0.0.0 Safari/537.36"
            ),
            locale="en-US",
            viewport={"width": 1280, "height": 900},
        )

        if has_storage:
            log_json(log, "info", "Using existing session storage", path=str(STORAGE_PATH))
            ctx = browser.new_context(storage_state=json.loads(STORAGE_PATH.read_text()), **context_args)
        else:
            log.info("Creating new browser context")
            ctx = browser.new_context(**context_args)
        page = ctx.new_page()

        # If no storage, perform login then -> persist storage_state
        if not has_storage:
            ensure_logged_in(page)
            ctx.storage_state(path=STORAGE_PATH.as_posix())
            log_json(log, "info", "Session persisted", path=str(STORAGE_PATH))

        # Go to profile once auth'd
        url = f"https://x.com/{handle}"
        log_json(log, "info", "Navigating to profile", url=url)
        page.goto(url, timeout=60000, wait_until="domcontentloaded")
        # Wait for tweets to render instead of networkidle, seems to work better
        try:
            page.wait_for_selector("article", timeout=60000)
        except PWTimeoutError:
            log_json(log, "error", "Timeout waiting for tweets to render", url=url)
            raise

        # Auto-scroll and collect up to max_count tweets !!!
        seen_ids = set()
        items = []
        last_new_at = time.time()
        start = time.time()
        while len(items) < max_count and (time.time() - start) < timeout_s:
            articles = page.locator("article:has(a[href*='/status/'])")
            total = articles.count()
            for idx in range(total):
                art = articles.nth(idx)
                tweet_url = None
                tweet_id = None
                try:
                    href = art.locator("a:has(time)").first.get_attribute("href")
                    if not href:
                        href = art.locator("a[href*='/status/']").first.get_attribute("href")
                    if href:
                        # Parse numeric status id from any variant like '/status/12345' or '/status/12345/analytics'.
                        m = re.search(r"/status/(\d+)", href)
                        if m:
                            tweet_id = m.group(1)
                            tweet_url = href
                except Exception:
                    tweet_id = None

                if tweet_id and tweet_id in seen_ids:
                    continue

                # date
                try:
                    date_val = art.locator("time").first.get_attribute("datetime")
                except Exception:
                    date_val = None

                # content
                text_blocks = []
                try:
                    text_blocks = art.locator("div[data-testid='tweetText']").all_inner_texts()
                except Exception:
                    pass
                content = "\n".join([t.strip() for t in text_blocks if t.strip()]) if text_blocks else art.inner_text()

                key = tweet_id or f"idx_{len(items)}_{idx}"
                if tweet_id:
                    seen_ids.add(tweet_id)
                items.append({
                    "id": tweet_id,
                    "url": tweet_url,
                    "date": date_val,
                    "content": content,
                })
                last_new_at = time.time()

                if len(items) >= max_count:
                    break

            if len(items) >= max_count:
                break

            # Scroll to load more, X has infinite scroll
            page.mouse.wheel(0, 2000)
            page.wait_for_timeout(scroll_wait_ms)

            # Break if no new items
            if (time.time() - last_new_at) > idle_s:
                break

        # Save to dump.json :3
        data = {str(i): {"date": it.get("date"), "content": it.get("content")} for i, it in enumerate(items)}
        output_path = Path("dump.json")
        with output_path.open("w", encoding="utf-8") as f:
            json.dump({"Tweets": data}, f, ensure_ascii=False, indent=2)

        log_json(log, "info", "Tweets extracted and saved", count=len(items), handle=handle, file=str(output_path))
        ctx.close()
        browser.close()
        return items

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Scrape tweets from an X profile")
    parser.add_argument("--handle", default=None, help="X handle without @ (or set X_HANDLE/TWITTER_HANDLE in .env)")
    parser.add_argument("--max", dest="max_count", type=int, default=100, help="Max tweets to collect")
    parser.add_argument("--timeout", dest="timeout_s", type=int, default=300, help="Overall timeout in seconds")
    parser.add_argument("--idle", dest="idle_s", type=int, default=10, help="Stop if no new items for this many seconds")
    parser.add_argument("--scroll-wait", dest="scroll_wait_ms", type=int, default=1200, help="Delay after each scroll in ms")
    parser.add_argument("--headless", dest="headless", action="store_true", help="Run browser in headless mode")
    parser.add_argument("--headed", dest="headed", action="store_true", help="Force headed mode (overrides headless)")

    args = parser.parse_args()
    # Resolve headless flag: default True unless --headed is passed
    headless = False if args.headed else True if args.headless else True
    # Resolve handle: CLI > env X_HANDLE > env TWITTER_HANDLE
    handle = args.handle or os.getenv("X_HANDLE") or os.getenv("TWITTER_HANDLE")
    if not handle:
        log.error("Missing handle. Pass --handle or set X_HANDLE/TWITTER_HANDLE in environment/.env")
        raise SystemExit(2)

    try:
        tweets = scrape_profile(
            handle,
            headless=headless,
            max_count=args.max_count,
            timeout_s=args.timeout_s,
            idle_s=args.idle_s,
            scroll_wait_ms=args.scroll_wait_ms,
        )
        # Preview
        print(tweets[:3] if isinstance(tweets, list) else tweets)
    except Exception:
        log.exception("Scrape failed")
