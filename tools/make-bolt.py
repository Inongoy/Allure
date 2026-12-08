"""Generate glowing lightning bolts for the living night sky.

A bolt is a fractal channel: a line from top to mid-sky, recursively subdivided with
a perpendicular random kick at each midpoint (midpoint-displacement), plus a few
forks that split off and fractalise on their own. It is rendered as a sharp near-white
core stacked over several blurred blue-white glow passes, on a transparent canvas
sized to the sky (2400x1350) so it drops straight onto the .sky layer stack with the
same `cover` framing and lines up with the clouds.

Output: images/bolt-a.webp, images/bolt-b.webp (+ 1200 phone cuts). CSS (flash.css)
flashes them in briefly and rarely, in step with a sheet-lightning cloud illumination,
and disables them entirely under prefers-reduced-motion.
"""

import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "images"

W, H = 2400, 1350

CORE = np.array([242, 248, 255], float)   # the channel: cold white, a hair of blue
GLOW = np.array([120, 170, 255], float)   # the halo: moon-blue so it sits in the sky


def _subdivide(rng, a, b, offset, levels):
    """Midpoint-displace segment a->b `levels` times; return the segment list."""
    segs = [(a, b)]
    off = offset
    for _ in range(levels):
        nxt = []
        for p, q in segs:
            mid = (p + q) / 2.0
            d = q - p
            perp = np.array([-d[1], d[0]], float)
            n = np.hypot(*perp)
            if n > 0:
                perp /= n
            mid = mid + perp * rng.uniform(-off, off)
            nxt.append((p, mid))
            nxt.append((mid, q))
        segs = nxt
        off *= 0.5
    return segs


def fractal_bolt(rng, start, end, offset, fork_prob=0.18):
    """A main channel plus a handful of thinner forks branching off it."""
    start = np.array(start, float)
    end = np.array(end, float)
    main = _subdivide(rng, start, end, offset, 7)

    forks = []
    for p, q in main:
        if rng.random() < fork_prob:
            d = q - p
            ang = rng.uniform(-0.7, 0.7)
            ca, sa = np.cos(ang), np.sin(ang)
            rot = np.array([ca * d[0] - sa * d[1], sa * d[0] + ca * d[1]])
            tip = p + rot * rng.uniform(6.0, 12.0)      # forks reach outward
            forks.append(_subdivide(rng, p, tip, offset * 0.5, 5))
    return main, forks


def _stroke(segs, width):
    im = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(im)
    for p, q in segs:
        d.line([tuple(p), tuple(q)], fill=255, width=width)
    return np.asarray(im, float) / 255.0


def make_bolt(seed, start, end, offset):
    rng = np.random.default_rng(seed)
    main, forks = fractal_bolt(rng, (start[0] * W, start[1] * H),
                               (end[0] * W, end[1] * H), offset)

    core = _stroke(main, 5)
    for f in forks:
        core = np.maximum(core, _stroke(f, 3))
    core_im = Image.fromarray((core * 255).astype(np.uint8))

    def blur(px):
        return np.asarray(core_im.filter(ImageFilter.GaussianBlur(px)), float) / 255.0

    tight, mid, wide = blur(3), blur(11), blur(30)

    core_a = np.clip(core + tight * 0.7, 0, 1)          # the bright filament
    glow_a = np.clip(mid * 0.55 + wide * 0.5, 0, 1)     # the soft halo
    alpha = np.clip(core_a * 0.95 + glow_a * 0.85, 0, 1)

    w = core_a[..., None]                                # white in the core, blue in the halo
    rgb = GLOW[None, None, :] * (1 - w) + CORE[None, None, :] * w

    out = np.zeros((H, W, 4), np.uint8)
    out[..., :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    out[..., 3] = (alpha * 255).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def save(im, stem, quality=80):
    im.save(OUT / f"{stem}.webp", "WEBP", quality=quality, method=6, exact=True)
    im.resize((1200, 675), Image.LANCZOS).save(
        OUT / f"{stem}-1200.webp", "WEBP", quality=quality - 2, method=6, exact=True)
    for f in (f"{stem}.webp", f"{stem}-1200.webp"):
        print(f"  {f:<18} {(OUT / f).stat().st_size/1024:6.0f} KB")


# FOUR bolts for a heavy storm, all clustered around the moon (~0.50). Their x is
# kept inside [0.35, 0.65]: the sky uses background-size:cover, and on a PORTRAIT
# phone that center-crops the 16:9 image hard horizontally to roughly x in
# [0.33, 0.67]. Bolts wider than that get sliced to edge stubs on phones, so they all
# live in the band that survives the crop. Each has its own seed/shape/reach so no two
# strikes look alike; between them they read as a sky full of lightning.
BOLTS = [
    ("bolt-a", dict(seed=3,  start=(0.40, -0.02), end=(0.36, 0.46), offset=140)),
    ("bolt-b", dict(seed=11, start=(0.61, -0.02), end=(0.65, 0.40), offset=125)),
    ("bolt-c", dict(seed=23, start=(0.45, -0.02), end=(0.49, 0.52), offset=115)),
    ("bolt-d", dict(seed=41, start=(0.57, -0.02), end=(0.53, 0.35), offset=130)),
    # Two more OUT in the side cloud banks, striking down into the clouds. These sit
    # wide, so they're cropped away on portrait phones (hidden there in flash.css) —
    # on desktop they light up the left and right cloud masses.
    ("bolt-e", dict(seed=57, start=(0.17, 0.04), end=(0.12, 0.55), offset=120)),
    ("bolt-f", dict(seed=71, start=(0.83, 0.04), end=(0.88, 0.50), offset=125)),
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", action="store_true")
    args = ap.parse_args()

    bolts = [(name, make_bolt(**kw)) for name, kw in BOLTS]

    if args.preview:
        # Drop them all on the real sky to judge placement/brightness.
        sky = Image.open(OUT / "night-sky-2400.webp").convert("RGBA")
        sky.alpha_composite(Image.open(OUT / "night-near-2400.webp"))
        comp = sky.copy()
        for _, im in bolts:
            comp.alpha_composite(im)
        p = ROOT / "tools" / "shots" / "_bolt.png"
        comp.convert("RGB").resize((1200, 675), Image.LANCZOS).save(p)
        print(f"preview -> {p}")
        return 0

    for name, im in bolts:
        save(im, name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
