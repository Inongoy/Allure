"""Measure real text-on-image contrast in the hero of every page.

Photographs now sit behind headlines on four pages, so "looks readable" is not a
check. Method: find where the text sits, then hide *only that text* and re-shoot,
so the sampled pixels are the true backdrop rather than the antialiased edges of
the glyphs themselves (which is what makes naive sampling report nonsense).

Reports the worst realistic backdrop (95th-percentile brightest pixel) against
the ink colour. WCAG: large text needs 3.0:1, body text 4.5:1.
"""

import sys

from playwright.sync_api import sync_playwright
from PIL import Image

BASE = "http://localhost:8080"
INK = (244, 239, 233)  # --ink

TARGETS = [
    ("index", "h1", 3.0),
    ("work", "h1", 3.0),
    ("services", "h1", 3.0),
    ("about", "h1", 3.0),
    ("contact", "h1", 3.0),
    ("work-midnight-frames", "h1", 3.0),
    ("index", ".hero__note", 4.5),
    ("work", ".archive-head__note p", 4.5),
    ("services", ".svc-hero .lede", 4.5),
    ("about", ".ab-hero .lede", 4.5),
    ("contact", ".ct-head > p:last-of-type", 4.5),
    # The flash caption sits over the moonlit night sky — the brightest backdrop on
    # the site, and the easiest place for white type to quietly stop being legible.
    ("index", ".flash__title", 3.0),
    ("index", ".flash__head .eyebrow", 4.5),
]


def luminance(rgb):
    def chan(c):
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (chan(v) for v in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def ratio(a, b):
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def main() -> int:
    problems = 0
    worst_overall = []

    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        page = ctx.new_page()

        for slug, selector, threshold in TARGETS:
            page.goto(f"{BASE}/{slug}.html", wait_until="load")
            page.wait_for_timeout(3500)

            el = page.query_selector(selector)
            if el is None:
                print(f"  {slug:<22} {selector:<28} !! not found")
                problems += 1
                continue

            # Targets below the fold sit outside the screenshot entirely, so the
            # crop would be empty (or invalid). Bring them on-screen and let any
            # scroll-triggered reveal settle before sampling.
            el.scroll_into_view_if_needed()
            page.wait_for_timeout(1500)

            box = el.bounding_box()
            if not box or box["width"] < 1 or box["height"] < 1:
                print(f"  {slug:<22} {selector:<28} !! no box")
                problems += 1
                continue

            # Hide the text itself; keep it in flow so nothing else shifts.
            page.evaluate("s => document.querySelector(s).style.visibility = 'hidden'", selector)
            page.wait_for_timeout(150)

            shot = "tools/shots/_contrast-tmp.png"
            page.screenshot(path=shot)
            im = Image.open(shot).convert("RGB")

            x0, y0 = max(0, int(box["x"])), max(0, int(box["y"]))
            x1 = min(im.width, int(box["x"] + box["width"]))
            y1 = min(im.height, int(box["y"] + box["height"]))
            crop = im.crop((x0, y0, x1, y1))

            px = list(crop.getdata())
            px.sort(key=luminance)
            worst = px[int(len(px) * 0.95)]          # brightest realistic backdrop
            r = ratio(worst, INK)

            ok = r >= threshold
            print(f"  {slug:<22} {selector:<28} {r:5.2f}:1  (need {threshold})  {'OK' if ok else 'FAIL'}")
            if not ok:
                problems += 1
                worst_overall.append((slug, selector, r, threshold))

        browser.close()

    if problems:
        print(f"\n{problems} contrast failure(s):")
        for slug, sel, r, t in worst_overall:
            print(f"  - {slug} {sel}: {r:.2f}:1, needs {t}:1")
    else:
        print("\nall hero text meets WCAG contrast over its backdrop")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
