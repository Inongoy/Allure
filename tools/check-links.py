"""Verify every local asset/link an HTML page references actually exists.

Catches the classic static-site failure: a renamed image or a leading-slash path
that works locally and 404s on GitHub Pages (served from /Allure/).
"""

import re
import sys
from pathlib import Path
from html.parser import HTMLParser

ROOT = Path(__file__).resolve().parent.parent
REF_ATTRS = {"src", "href", "poster"}


class Refs(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.refs: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        for name, value in attrs:
            if not value:
                continue
            if name in REF_ATTRS:
                self.refs.append(value)
            elif name == "srcset":
                self.refs += [
                    part.strip().split()[0]
                    for part in value.split(",")
                    if part.strip()
                ]


def main() -> int:
    pages = sorted(ROOT.glob("*.html"))
    if not pages:
        print("no pages found", file=sys.stderr)
        return 1

    problems = 0
    for page in pages:
        parser = Refs()
        parser.feed(page.read_text(encoding="utf-8"))

        bad: list[str] = []
        for ref in parser.refs:
            if re.match(r"^(https?:|mailto:|data:|#|//)", ref):
                continue
            if ref.startswith("/"):
                # Absolute paths break under the /Allure/ project-page base path.
                bad.append(f"{ref}  (absolute path — 404s on GitHub Pages)")
                continue
            target = (ROOT / ref.split("#")[0].split("?")[0]).resolve()
            if not target.exists():
                bad.append(f"{ref}  (missing)")

        status = "OK" if not bad else f"{len(bad)} BROKEN"
        print(f"{page.name:<28} {len(parser.refs):>3} refs   {status}")
        for item in bad:
            print(f"    - {item}")
        problems += len(bad)

    print("\nall references resolve" if not problems else f"\n{problems} broken reference(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
