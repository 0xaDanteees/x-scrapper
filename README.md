# X (Twitter) Profile Scraper

Scrape tweets from an X (Twitter) profile using Playwright. Supports session reuse (storage state), infinite scroll, deduplication by tweet ID, and configurable limits via CLI flags.

Note: Use responsibly and in accordance with the X Terms of Service. This project is for personal/educational purposes.

## Features

- Login once, then reuse session with `auth.json`.
- Scrolls the profile timeline and collects up to a configurable max.
- Robust tweet ID extraction from the canonical permalink.
- Structured logs: human-friendly console + rotating JSON log file.
- Saves output to `mentalDump.json` with dates and content.

## Requirements

- Python 3.9+
- Playwright (installed via `requirements.txt`)
- A Chromium browser that Playwright manages automatically

Install deps:

```bash
env/bin/pip install -r requirements.txt
# If Playwright browsers not installed yet (usually automatic via requirements):
# env/bin/python -m playwright install chromium
```

## Configuration

Environment variables (via shell or `.env`):

- `X_HANDLE` or `TWITTER_HANDLE`: default handle if `--handle` is not provided.
- Logging (optional):
  - `LOG_LEVEL` (default `INFO`)
  - `LOG_FILE` (default `logs/app.log`)
  - `LOG_MAX_BYTES` (default `2MB`)
  - `LOG_BACKUP_COUNT` (default `3`)

Example `.env`:

```
X_HANDLE=_user_
LOG_LEVEL=INFO
```

## Usage

First run will open a headed browser if no `auth.json` exists so you can complete login manually (including 2FA). Subsequent runs can be headless.

```bash
# Basic: use handle from env
python3 scrappe.py

# Explicit handle and more tweets
python3 scrappe.py --handle some_user --max 500

# Larger runs: extend timeouts/scroll pacing
python3 scrappe.py \
  --handle some_user \
  --max 1000 \
  --timeout 600 \
  --idle 12 \
  --scroll-wait 1500

# Force headed or headless
python3 scrappe.py --headed
python3 scrappe.py --headless
```

### CLI Flags

- `--handle`: X username without `@`. If omitted, uses `X_HANDLE` or `TWITTER_HANDLE`.
- `--max`: max tweets to collect (default 100).
- `--timeout`: overall time budget in seconds (default 300).
- `--idle`: stop if no new items appear for this many seconds (default 10).
- `--scroll-wait`: delay after each scroll, in milliseconds (default 1200).
- `--headed` / `--headless`: browser mode. If no session exists, headed is forced once for login.

## Output

`scrappe.py` writes `dump.json` like:

```json
{
  "Tweets": {
    "0": {
      "date": "2024-12-24T21:44:28.000Z",
      "content": "Untitled 02 | 06.23.2014."
    },
    "1": { "date": "...", "content": "..." }
  }
}
```

Logs are written to console and to a rotating JSON log at `logs/app.log`.

## Notes & Tips

- Infinite scroll on X can be slow or rate-limited; increase `--timeout`, `--idle`, and `--scroll-wait` for deeper history.
- If you want only original posts (no replies/retweets), add filtering in `scrappe.py` based on author or tweet metadata.
- If login fails to detect, re-run and ensure you complete 2FA; storage is saved as `auth.json`.

## Project Files

- `scrappe.py`: main scraper logic and CLI.
- `logger.py`: console and JSON-structured logging utilities.
- `requirements.txt`: Python dependencies.
- `.env` (optional): environment variable settings.
- `.gitignore`: excludes logs, env, auth, etc.

## Legal

This code is provided as-is. You are responsible for complying with all applicable laws and the X (Twitter) Terms of Service when using this project.
