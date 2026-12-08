"""Drive the real site in a browser: screenshot every page, report console errors
and failed requests. This is the check that catches what static parsing cannot.
"""

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "tools" / "shots"
BASE = "http://localhost:8080"

PAGES = ["index", "work", "work-midnight-frames", "services", "about", "contact"]
VIEWPORTS = {"desktop": (1440, 900), "mobile": (390, 844)}


def main() -> int:
    SHOTS.mkdir(parents=True, exist_ok=True)
    problems = 0

    with sync_playwright() as p:
        browser = p.chromium.launch()

        for name, (w, h) in VIEWPORTS.items():
            ctx = browser.new_context(viewport={"width": w, "height": h})
            page = ctx.new_page()

            errors: list[str] = []
            page.on(
                "console",
                lambda m: errors.append(f"console.{m.type}: {m.text}")
                if m.type == "error"
                else None,
            )
            page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
            # An aborted request is not a broken one: Chromium cancels the
            # preload="none" hover-preview video on teardown, which is expected.
            page.on(
                "requestfailed",
                lambda r: errors.append(f"request failed: {r.url} ({r.failure})")
                if "ABORTED" not in (r.failure or "").upper()
                else None,
            )

            for slug in PAGES:
                errors.clear()
                # Not networkidle: the looping hero video streams forever, so the
                # network never goes idle and the wait would always time out.
                page.goto(f"{BASE}/{slug}.html", wait_until="load")
                # Let the chapter curtain lift and the hero unmask settle.
                page.wait_for_timeout(3200)
                page.screenshot(path=SHOTS / f"{slug}-{name}.png")

                # Full-page shot on desktop only — that's where layout breaks show.
                if name == "desktop":
                    # Scroll through first: reveals are IntersectionObserver-driven,
                    # and a full_page capture does not scroll, so without this every
                    # below-fold section photographs as empty.
                    # behavior:'instant' is required: the site sets
                    # `html { scroll-behavior: smooth }`, so a default scrollTo
                    # animates and the loop races ahead of the real scroll
                    # position — leaving lower sections never intersected.
                    page.evaluate(
                        """async () => {
                            const step = window.innerHeight * 0.7;
                            const wait = ms => new Promise(r => setTimeout(r, ms));
                            for (let y = 0; y < document.documentElement.scrollHeight; y += step) {
                                window.scrollTo({ top: y, behavior: 'instant' });
                                await wait(200);
                            }
                            window.scrollTo({ top: 0, behavior: 'instant' });
                            await wait(500);
                        }"""
                    )
                    page.wait_for_timeout(1200)
                    page.screenshot(
                        path=SHOTS / f"{slug}-full.png", full_page=True
                    )

                flag = "OK" if not errors else f"{len(errors)} ISSUE(S)"
                print(f"{slug:<24} {name:<8} {flag}")
                for err in errors:
                    print(f"    - {err}")
                problems += len(errors)

            ctx.close()

        browser.close()

    print("\nno console/network errors" if not problems else f"\n{problems} issue(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
