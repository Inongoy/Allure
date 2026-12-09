# Allure

Allure is a website for a made-up creative media agency, "Allure Creative Collective". It is a static multi-page site with a dark, warm look, a lot of motion and a few experiments I wanted to try.

**Live:** https://inongoy.github.io/Allure/

## Why I built it

I wanted a front-end project where I controlled every detail: the design system, the animation and the performance. I used it to learn modern CSS features, work on accessibility, and write small Python scripts to check my own work.

## Pages

| Page | File |
| --- | --- |
| Home | `index.html` |
| Work (archive) | `work.html` |
| Project detail | `work-midnight-frames.html` |
| Services | `services.html` |
| About | `about.html` |
| Contact | `contact.html` |

## Features

- Cross-document View Transitions (`@view-transition` in `allure.css`) for the cut between pages. Browsers without support just navigate normally.
- A design system in `Assets/css/allure.css`: colour tokens, type scale, motion curves, nav, grain, cursor, reveals and footer. Each page adds one page stylesheet on top.
- Fonts: Fraunces for display text and Inter for body text, loaded from Google Fonts. Both are changed through the `--display` and `--body` tokens.
- "Living flash sheet": a tattoo artwork cut into 70 separate pieces that fly in from the screen edges, assemble, then float and react to hover. `tools/cut-flash.py` does the cutting and writes the pieces into `index.html`.
- "Ember Metro" (`aero.css`): a glossy, frosted-glass 2000s style layer. It is only an overlay, so removing its `<link>` tags returns the site to its normal look.
- Reduced motion is respected. The "start hidden, animate in" styles are gated behind a `.js` class, so the site is still readable with JavaScript off.
- Images: the originals in `images/` are about 290 MB and are not served. `tools/optimize-images.py` makes WebP copies at three widths plus a small blur-up placeholder in `images/opt/`, and the pages only use those.
- Contact form that sends from the browser with EmailJS. There is no backend. The IDs go in the `EMAILJS` block at the top of `Assets/js/contact.js`.
- Each service in `services.html` is a self-contained `<section class="svc-module">`, so it can be moved to its own page by copying the block.

## Built with

HTML, CSS and vanilla JavaScript, with no framework and no build step. Python scripts in `tools/` for image processing and checks. EmailJS for the contact form. Hosted on GitHub Pages.

## Getting started

You only need a browser to look at it.

```bash
git clone https://github.com/Inongoy/Allure.git
cd Allure
python -m http.server 8080
```

Then open `http://localhost:8080`. The repo is large because of the image and video masters, so the clone takes a while.

To regenerate the optimized images after adding a master:

```bash
python tools/optimize-images.py
```

The scripts in `tools/` have their own Python dependencies. I did not list them, so check the imports at the top of each script.

## Checks

I wrote a few scripts to check my own changes. Start the local server first, then in another shell:

```bash
python tools/check-links.py       # every local reference resolves
python tools/check-nojs.py        # pages are readable with JS disabled
python tools/check-nav.py         # mobile menu opens and closes
python tools/check-behavior.py    # reduced motion and the contact form
python tools/check-contrast.py    # hero text stays readable over its photo
python tools/shoot.py             # screenshots to tools/shots/
```

## Things I learned

- Never put `backdrop-filter`, `transform`, `filter` or `will-change: transform` on `.nav`. Any of them turns the nav into the containing block for the `position: fixed` mobile menu, and the menu opens as a thin sliver. That is why the nav frost is desktop only.
- `body` has a transparent background on purpose. The bokeh layer sits at `z-index: -1`, and an opaque body would paint over it. `html` paints the base colour instead.
- The flash sheet artwork is black ink on white, so it stays on a paper background. Inverting it would break the art.
- The artwork's strokes run through several icons, so automatic detection of connected shapes could not split it. I placed some regions by hand in `cut-flash.py`.

## License

All rights reserved. This repo is proprietary and not open source. See [LICENSE](LICENSE) for the terms. Permission requests: AllureCreativeCollective@gmail.com
