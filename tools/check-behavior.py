"""Behavioural checks: reduced-motion, and the contact form actually driven.

Static analysis cannot tell you whether the form validates, whether the honeypot
works, or whether a reduced-motion visitor is left staring at invisible content.
"""

import sys

from playwright.sync_api import sync_playwright

BASE = "http://localhost:8080"
PAGES = ["index", "work", "work-midnight-frames", "services", "about", "contact"]


def check_reduced_motion(browser) -> int:
    """With prefers-reduced-motion, content must still be fully visible."""
    ctx = browser.new_context(
        viewport={"width": 1440, "height": 900}, reduced_motion="reduce"
    )
    page = ctx.new_page()
    problems = 0

    for slug in PAGES:
        page.goto(f"{BASE}/{slug}.html", wait_until="load")
        page.wait_for_timeout(1200)

        hidden = page.evaluate(
            """() => {
                const out = [];
                for (const el of document.querySelectorAll('.reveal, .unmask > span, h1')) {
                    const s = getComputedStyle(el);
                    if (parseFloat(s.opacity) < 0.99) out.push(el.className || el.tagName);
                }
                // The chapter curtain must never linger for a reduced-motion visitor.
                if (document.querySelector('.chapter')) out.push('chapter curtain still present');
                return out;
            }"""
        )

        print(f"  {slug:<24} {'OK' if not hidden else f'{len(hidden)} HIDDEN'}")
        for h in hidden[:4]:
            print(f"      - {h}")
        problems += len(hidden)

    ctx.close()
    return problems


def check_form(browser) -> int:
    """Drive the contact form: validation, honeypot, and the send path."""
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    problems = 0

    # mailto: navigation would otherwise escape the page; swallow it and record.
    page.goto(f"{BASE}/contact.html", wait_until="load")
    page.wait_for_timeout(800)

    # 1. Empty submit must be blocked by validation, not sent.
    page.click("[data-send]")
    page.wait_for_timeout(400)
    validated = page.evaluate(
        "() => document.querySelector('.ct-form').classList.contains('is-validated')"
    )
    invalid = page.evaluate("() => !document.querySelector('#ct-name').checkValidity()")
    if validated and invalid:
        print("  empty submit           OK — blocked by validation")
    else:
        problems += 1
        print("  empty submit           BROKEN — form did not block an empty send")

    # 2. Honeypot filled => treated as a bot, silently accepted, form cleared.
    page.fill("#ct-name", "Bot")
    page.fill("#ct-email", "bot@spam.test")
    page.fill("#ct-message", "buy pills")
    page.evaluate("() => { document.querySelector('#ct-website').value = 'http://spam'; }")
    page.click("[data-send]")
    page.wait_for_timeout(500)
    if page.input_value("#ct-name") == "":
        print("  honeypot               OK — bot submission absorbed and form reset")
    else:
        problems += 1
        print("  honeypot               BROKEN — bot path did not absorb the submit")

    # 3. Real submit, EmailJS unconfigured => must fall back to mailto, not fail silently.
    page.goto(f"{BASE}/contact.html", wait_until="load")
    page.wait_for_timeout(600)
    mailto = []
    page.on("request", lambda r: mailto.append(r.url) if r.url.startswith("mailto:") else None)
    page.route("mailto:**", lambda route: route.abort())

    page.fill("#ct-name", "Real Person")
    page.fill("#ct-email", "real@studio.com")
    page.fill("#ct-message", "We want the thing nobody scrolls past.")
    page.click("[data-send]")
    page.wait_for_timeout(900)

    status = page.text_content("[data-status]") or ""
    if status.strip():
        print(f"  unconfigured send      OK — user told: {status.strip()!r}")
    else:
        problems += 1
        print("  unconfigured send      BROKEN — silent drop, no feedback to the sender")

    ctx.close()
    return problems


def main() -> int:
    with sync_playwright() as p:
        browser = p.chromium.launch()

        print("prefers-reduced-motion:")
        problems = check_reduced_motion(browser)

        print("\ncontact form:")
        problems += check_form(browser)

        browser.close()

    print("\nall behaviour checks pass" if not problems else f"\n{problems} failure(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
