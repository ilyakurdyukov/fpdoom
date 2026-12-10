#!/usr/bin/env python3
"""Run one Playwright workflow on Browserless managed browsers.

The browser runs at Browserless, not on this machine: Playwright only connects
to it over CDP. The token comes from the BROWSERLESS_TOKEN environment
variable, or from a .env file in the project folder (see .env.example).

Usage:
    python3 scripts/browserless_check.py [URL]
"""
from __future__ import annotations

import os
import pathlib
import sys

DEFAULT_ENDPOINT = "wss://production-sfo.browserless.io"
DEFAULT_URL = "https://example.com/"
ENV_FILE = pathlib.Path(__file__).resolve().parent.parent / ".env"


def load_env_file(path=ENV_FILE):
    """Copy KEY=VALUE lines from a .env file into the environment."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip("'\""))


def endpoint(token):
    """Browserless CDP address, with the token as a query parameter."""
    host = os.environ.get("BROWSERLESS_ENDPOINT", DEFAULT_ENDPOINT).strip()
    return f"{host.rstrip('/')}?token={token}"


def run(url, token):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        # Connect to the remote browser instead of launching a local one.
        browser = pw.chromium.connect_over_cdp(endpoint(token))
        try:
            # The default context keeps the Browserless launch settings.
            context = browser.contexts[0] if browser.contexts else browser.new_context()
            page = context.new_page()
            response = page.goto(url, wait_until="domcontentloaded")
            status = response.status if response else "?"
            print(f"HTTP {status} - {page.title()}")
        finally:
            browser.close()


def main(argv):
    load_env_file()
    token = os.environ.get("BROWSERLESS_TOKEN", "").strip()
    if not token:
        print("BROWSERLESS_TOKEN is empty. Copy .env.example to .env and add your token.",
              file=sys.stderr)
        return 2
    url = argv[1] if len(argv) > 1 else DEFAULT_URL
    try:
        run(url, token)
    except Exception as exc:  # report the failure without leaking the token
        print(f"Browserless run failed: {str(exc).replace(token, '<token>')}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
