# Allure

Creative Media &middot; A creative collective disguised as a media agency.

**Live:** https://inongoy.github.io/Allure/

> **© 2026 Innocent Ngoy / Allure Creative Collective — All Rights Reserved.**
> This repository is **proprietary and not open source.** No permission is granted to
> copy, fork for reuse, modify, redistribute, or reuse any part of the code or design.
> See [LICENSE](LICENSE).

---

## Stack

A static, multi-page site. No build step, no framework — open `index.html` and it
runs. Deployed straight from the repo to GitHub Pages.

Because it is multi-page, the "chapter cut" between pages uses the **cross-document
View Transitions API** (`@view-transition` in `allure.css`). Browsers without it
simply navigate normally.

| Page | File |
|---|---|
| Home | `index.html` |
| Work (archive) | `work.html` |
| Project detail | `work-midnight-frames.html` |
| Services | `services.html` |
| About | `about.html` |
| Contact | `contact.html` |

## Design system

`Assets/css/allure.css` holds every token (palette, type scale, motion curves) and
the global systems: nav, grain, ember cursor, magnetic CTA, reveals, chapter
transitions, footer. Every page inherits it, then adds one page stylesheet.

The accent is used **as heat** — light and glow against warm black, never a flat
fill across a large area.

```
--base    #0B0A0A    --ink   #F4EFE9    --ember-red    #E8412C
--surface #161311    --muted #8A817C    --ember-orange #FF6A1A
                                        --ember-pink   #FF5FA2
```

Type: **Fraunces** (display) + **Inter** (body), both SIL OFL, loaded from Google
Fonts. Swap them in one place — the `--display` / `--body` tokens.

### The five signature moments

Hero unmask · chapter cut between pages · work covers (parallax + video on hover) ·
magnetic CTA · ambient ember cursor. Nothing else gets to be big. All of it
respects `prefers-reduced-motion`.

### Progressive enhancement

Every "starts hidden, animates in" style is gated behind a `.js` class set before
first paint. **Without JavaScript the site is fully legible** — no motion, all
content. `tools/check-nojs.py` enforces this; do not add a bare `opacity: 0`.

## Services are modular

Each capability in `services.html` is a self-contained `<section class="svc-module">`.
To graduate one into its own sub-page: copy the block into `services-<name>.html`,
link `allure.css` + `services.css`, done. No rebuild.

## Images

`images/` holds the masters (~290 MB) and is never served. `tools/optimize-images.py`
generates `images/opt/` — WebP at three widths plus a tiny blur-up placeholder per
image (~20 MB total, a 93% reduction). Pages only ever reference `images/opt/`.

After adding a master:

```bash
python tools/optimize-images.py
```

## Contact form

EmailJS, browser-side, no backend. Paste your three IDs into the `EMAILJS` block at
the top of `Assets/js/contact.js`. Until you do, the form falls back to opening the
visitor's mail client with the message pre-filled — it never silently drops an
enquiry. Template variables: `{{from_name}} {{reply_to}} {{company}} {{message}}`.

## Verifying a change

```bash
python -m http.server 8080          # then, in another shell:
python tools/check-links.py         # every local ref resolves
python tools/check-nojs.py          # pages legible with JS disabled
python tools/check-nav.py           # mobile menu opens and closes
python tools/check-behavior.py      # reduced-motion + contact form
python tools/check-contrast.py      # hero text stays readable over its photo
python tools/shoot.py               # screenshots -> tools/shots/
```

## The living flash sheet

The tattoo artwork (`images/flash.jpeg`) is cut into 70 independent pieces by
`tools/cut-flash.py`, which also injects them into `index.html`. They fly in from
the screen edges and assemble; the free ones then float, twinkle and lift on hover.

```bash
python tools/cut-flash.py --review    # labelled contact sheet — LOOK before cutting
python tools/cut-flash.py             # export pieces + inject into index.html
```

Four things about it are non-obvious and were each learned the hard way:

- **Connectivity cannot cut this artwork.** The script's swashes are drawn *through*
  the wolf, gloves, heart and mace, so a single component swallows 71% of the ink
  even with zero dilation. Colour separates the fused icons — but only their fills;
  every outline is black. Hence the hand-placed `REGIONS`.
- **A region box cuts through ink, and a cut piece can't move relative to its
  neighbour** without the severed stroke visibly shearing. Cut pieces are flagged
  `welded`: they fly in freely (mid-flight nobody sees a join) but at rest they hold
  a locked offset and *glow* on hover instead of lifting. Only box what connectivity
  genuinely can't handle — the sun, smiley, chain and bolt are deliberately left to
  connectivity so they stay free.
- **Every ink pixel must land in exactly one piece.** Sub-threshold leftovers are not
  all noise: a swash offcut can fall under the speck filter, and dropping it punches
  a hole in the line. Orphans are folded into the script piece. The reassembly is
  verified pixel-exact against the original.
- **The sheet is on PAPER, and that is not decoration.** The art is black ink on
  white; on the warm-black page it would vanish entirely. Recolouring would wreck it
  (the tiger's black stripes would invert to white). Flash sheets live on paper.

## "Ember Metro" (`aero.css`)

The 2000s layer: Frutiger Aero's gloss / frosted glass / bloom / bokeh / lens flare
plus Metro's flat live-tiles — rendered in warm-black + ember instead of aqua + lime.

It is **purely additive**. It is linked last on every page and only ever overlays;
nothing else depends on it. Delete the six `<link>` tags and the site returns to its
editorial self.

Two things in it are load-bearing and easy to break:

- **Never put `backdrop-filter`, `transform`, `filter` or `will-change: transform` on
  `.nav`.** Any of them makes the nav a containing block for the `position: fixed`
  menu sheet inside it, and the mobile menu opens as a 5.5rem sliver. This is why the
  nav's frost is desktop-only. `check-nav.py` tests the scrolled (`.is-stuck`) state
  specifically, because at scroll 0 the bug is invisible.
- **`body { background: transparent }`** is deliberate: the bokeh field is a fixed
  `z-index: -1` layer, and a negative child paints *before* its parent's background
  box, so an opaque `body` fill would bury it. `html` paints `--base` to the canvas.

## Hero backdrops

Every hero except Home (video) and the project page (its own full-bleed frame)
uses the shared `.hero-media` + `.hero-veil` pair from `allure.css`. Drop those two
divs in as the first children of a `position: relative; isolation: isolate` hero and
the type keeps its contrast for free. Run `check-contrast.py` after changing a hero
image — it hides the text, samples the real backdrop, and enforces WCAG.

## License & copyright

© 2026 Innocent Ngoy, operating as **Allure Creative Collective** (Ontario, Canada).
**All Rights Reserved.**

This code and design are **proprietary — not open source and not licensed for reuse.**
You may **not** copy, download for reuse, fork or clone for reuse, mirror, modify,
create derivative or "inspired-by" works, redistribute, or use any part of this
repository — its code, structure, or design — in any other project, whether commercial
or non-commercial, without prior written permission. A fork or clone created through
GitHub's interface grants no such right. See [LICENSE](LICENSE) for the full,
binding terms. Permission requests: **AllureCreativeCollective@gmail.com**.
