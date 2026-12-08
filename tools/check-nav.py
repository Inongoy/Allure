"""Mobile nav sheet: assert it is fully off-screen when closed, and covers the
viewport when open.

Guards the containing-block trap: if anything ever puts a `transform` back on
.nav, this fixed sheet re-anchors to the 5.5rem bar instead of the viewport and
leaks its links across the header.
"""

import sys

from playwright.sync_api import sync_playwright

BASE = "http://localhost:8080"


def main() -> int:
    problems = 0

    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 390, "height": 844})
        page = ctx.new_page()
        page.goto(f"{BASE}/index.html", wait_until="load")
        # Wait for the chapter curtain to actually leave the DOM rather than
        # sleeping a guessed interval — it sits above the nav and swallows clicks,
        # and a fixed sleep races its lift under load.
        page.wait_for_selector(".chapter", state="detached", timeout=15000)
        page.wait_for_timeout(400)

        links = page.locator(".nav__links")
        toggle = page.locator("[data-nav-toggle]")

        # Closed: the sheet must sit entirely above the viewport.
        box = links.bounding_box()
        if box and box["y"] + box["height"] > 1:
            problems += 1
            print(f"CLOSED  BROKEN — sheet bottom at y={box['y'] + box['height']:.0f}px "
                  f"(should be <= 0; it is leaking into the header)")
        else:
            print("CLOSED  OK — sheet fully off-screen")

        page.screenshot(path="tools/shots/_nav-closed.png")

        # Open: it must cover the viewport, and the toggle must remain clickable.
        toggle.click()
        page.wait_for_timeout(900)
        box = links.bounding_box()
        if not box or box["height"] < 700:
            problems += 1
            print(f"OPEN    BROKEN — sheet height {box['height'] if box else 0:.0f}px "
                  f"(should fill the 844px viewport)")
        else:
            print(f"OPEN    OK — sheet fills viewport ({box['height']:.0f}px)")

        if toggle.get_attribute("aria-expanded") != "true":
            problems += 1
            print("OPEN    BROKEN — aria-expanded not set to true")

        page.screenshot(path="tools/shots/_nav-open.png")

        # And it must close again.
        toggle.click()
        page.wait_for_timeout(900)
        box = links.bounding_box()
        if box and box["y"] + box["height"] > 1:
            problems += 1
            print("RECLOSE BROKEN — sheet did not return off-screen")
        else:
            print("RECLOSE OK")

        # STUCK STATE. This is the case that actually shipped broken: once the bar
        # goes .is-stuck it gains a backdrop-filter, which — exactly like transform —
        # makes .nav the containing block for the fixed sheet inside it. The sheet
        # then sizes to the 5.5rem bar and opens as a sliver. Only reachable after a
        # scroll, so testing at scrollY 0 alone will never catch it.
        page.evaluate("() => window.scrollTo({top: 900, behavior: 'instant'})")
        page.wait_for_timeout(500)
        page.evaluate("() => window.scrollTo({top: 700, behavior: 'instant'})")  # re-emerge
        page.wait_for_timeout(900)

        stuck = page.locator(".nav").evaluate("e => e.classList.contains('is-stuck')")
        if not stuck:
            problems += 1
            print("STUCK   BROKEN — nav never went .is-stuck; test is not exercising the case")
        else:
            toggle.click()
            page.wait_for_timeout(900)
            box = links.bounding_box()
            if not box or box["height"] < 700:
                problems += 1
                h = box["height"] if box else 0
                print(f"STUCK   BROKEN — sheet is {h:.0f}px while scrolled "
                      f"(should fill the 844px viewport); .nav is a containing block")
            else:
                print(f"STUCK   OK — sheet still fills viewport while scrolled ({box['height']:.0f}px)")

        browser.close()

    print("\nmobile nav correct" if not problems else f"\n{problems} nav failure(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
