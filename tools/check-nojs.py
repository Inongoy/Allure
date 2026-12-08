"""Load every page with JavaScript disabled and assert the content is actually
visible.

The site hides things (reveals, blur-up images, the chapter curtain) so it can
animate them in. Every one of those states is gated behind .js — if a gate is
ever missed, the page renders as a blank black screen for anyone whose JS failed.
That is the failure this guards against.
"""

import sys

from playwright.sync_api import sync_playwright

BASE = "http://localhost:8080"

# page -> a selector that must be on-screen and opaque without JS.
MUST_SEE = {
    "index": ["h1", ".cover__img", ".statement__body"],
    "work": ["h1", ".chapter-item__img", ".chapter-item__title"],
    "work-midnight-frames": ["h1", ".pj-gallery img", ".pj-hero__title"],
    "services": ["h1", ".svc-module__media img", ".svc-module__claim"],
    "about": ["h1", ".ab-portrait img", ".ab-manifesto__body p"],
    "contact": ["h1", ".ct-form", ".ct-card__value"],
}


def main() -> int:
    problems = 0

    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(java_script_enabled=False)
        page = ctx.new_page()

        for slug, selectors in MUST_SEE.items():
            page.goto(f"{BASE}/{slug}.html", wait_until="load")
            bad = []

            for sel in selectors:
                el = page.query_selector(sel)
                if el is None:
                    bad.append(f"{sel} — not found")
                    continue
                if not el.is_visible():
                    bad.append(f"{sel} — not visible")
                    continue
                opacity = page.evaluate(
                    "el => getComputedStyle(el).opacity", el
                )
                if float(opacity) < 0.99:
                    bad.append(f"{sel} — opacity {opacity} (invisible without JS)")

            # The chapter curtain must never survive without JS: nothing would lift it.
            curtain = page.query_selector(".chapter")
            if curtain and curtain.is_visible():
                bad.append(".chapter — curtain visible with no JS to lift it")

            print(f"{slug:<24} {'OK' if not bad else f'{len(bad)} BROKEN'}")
            for item in bad:
                print(f"    - {item}")
            problems += len(bad)

        browser.close()

    print(
        "\nall pages legible with JavaScript disabled"
        if not problems
        else f"\n{problems} no-JS failure(s)"
    )
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
