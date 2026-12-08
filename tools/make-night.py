"""Generate the moonlit starry-night backdrop for the flash sheet — in LAYERS.

Not a flat gradient with dots on it. The clouds are fractal (fBm) density, and the
light is actually MARCHED through that density toward the moon — so the cloud edges
facing the moon go bright and their interiors fall into shadow. That backlit rim is
the whole reason it reads as sky rather than as texture.

WHY LAYERS. The backdrop has to feel ALIVE — like soaring through the clouds with
the moon beaming over them. A single baked image can only Ken-Burns as one flat
plane. So the scene is split into parts that move independently:

    night-sky-*      RGB   deep sky + stars + moon. The still backdrop.
    night-far-*      RGBA  a thin, high cloud veil. Drifts slowly (far away).
    night-near-*     RGBA  big billowed cumulus. Drifts faster (close, rushing past).

CSS stacks them (Assets/css/flash.css) and drifts the two cloud planes at different
speeds; the speed difference IS the parallax that sells the flight. The moon gets a
glow that breathes. Under prefers-reduced-motion everything is pinned and the stack
composites back to one still, complete night.
"""

import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "images"

W, H = 2400, 1350
MOON = (0.50, 0.17)          # moon position, as a fraction of the canvas
MX, MY = MOON[0] * W, MOON[1] * H

# Deep night palette, warmed very slightly so it sits with the site's warm black.
SKY_TOP = np.array([8, 14, 36], float)
SKY_MID = np.array([18, 34, 74], float)
SKY_LOW = np.array([34, 62, 112], float)
MOONLIGHT = np.array([226, 238, 255], float)
# The cloud's SHADOW side. Far from black on purpose: a moonlit cumulus in shadow is
# still deep blue, and a black interior reads as a hole punched in the sky.
CLOUD_DARK = np.array([30, 46, 92], float)


def value_noise(shape, cells, rng):
    """Smooth random field: coarse lattice, then interpolated up."""
    gy, gx = cells
    lattice = rng.random((gy + 1, gx + 1))
    zy, zx = shape[0] / lattice.shape[0], shape[1] / lattice.shape[1]
    return ndimage.zoom(lattice, (zy, zx), order=3)[: shape[0], : shape[1]]


def fbm(shape, rng, octaves=6, base=3, gain=0.5, lacunarity=2.0):
    """Fractal Brownian motion — the cloud density field."""
    out = np.zeros(shape)
    amp, cells, norm = 1.0, base, 0.0
    for _ in range(octaves):
        n = value_noise(shape, (max(1, int(cells)),
                                 max(1, int(cells * shape[1] / shape[0]))), rng)
        out += amp * n
        norm += amp
        amp *= gain
        cells *= lacunarity
    return out / norm


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def coords():
    yy, xx = np.mgrid[0:H, 0:W].astype(float)
    return yy, xx, xx / W, yy / H


def vignette(u, v, amount=0.42):
    return 1.0 - amount * smoothstep(0.45, 1.15, np.hypot(u - 0.5, (v - 0.5) * 0.75) * 1.6)


def build_sky():
    """Deep sky + stars + a moon that beams. No clouds — those are their own layers."""
    yy, xx, u, v = coords()

    sky = (SKY_TOP[None, None, :] * (1 - smoothstep(0.0, 0.75, v))[..., None]
           + SKY_MID[None, None, :] * smoothstep(0.0, 0.75, v)[..., None])
    sky += SKY_LOW[None, None, :] * smoothstep(0.62, 1.0, v)[..., None] * 0.55

    # ---- stars — denser and brighter high in the frame, where clouds thin out ----
    rng = np.random.default_rng(7)
    star = np.zeros((H, W))
    n_stars = 5200
    sx = rng.integers(0, W, n_stars)
    sy = (rng.power(2.2, n_stars) * H * 0.78).astype(int)
    mag = rng.power(3.0, n_stars)
    np.add.at(star, (sy, sx), mag)
    star = np.asarray(
        Image.fromarray((np.clip(star, 0, 1) * 255).astype(np.uint8))
        .filter(ImageFilter.GaussianBlur(0.6))
    ).astype(float) / 255.0
    halo = np.asarray(
        Image.fromarray((np.clip(star, 0, 1) * 255).astype(np.uint8))
        .filter(ImageFilter.GaussianBlur(3.5))
    ).astype(float) / 255.0
    sky += (star[..., None] * 235 + halo[..., None] * 55) * np.array([0.92, 0.95, 1.0])

    # ---- the moon, loud and proud ----------------------------------------
    # Bigger disc and a stronger, wider glow than the old bake — the CSS then breathes
    # a bloom on top of this so it visibly beams. The falloff is kept soft so the
    # halo dissolves into the sky instead of ending on a ring.
    dist = np.hypot(xx - MX, yy - MY)
    disc = smoothstep(30, 15, dist)
    glow = np.exp(-dist / 230.0) * 1.05 + np.exp(-dist / 720.0) * 0.42
    sky += disc[..., None] * MOONLIGHT * 1.22
    sky += glow[..., None] * MOONLIGHT * 0.60

    sky = np.clip(sky, 0, 255) * 0.9
    sky *= vignette(u, v)[..., None]
    return Image.fromarray(np.clip(sky, 0, 255).astype(np.uint8), "RGB")


def build_clouds(seed, lo_top, lo_base, octaves, base, opacity, dim, edge_fade):
    """One transparent cumulus plane: colour = moonlit cloud, alpha = its density.

    Composited 'over' the sky in the browser this is identical to baking it in
    (result = lit*a + sky*(1-a)) — but now it can move on its own.
    """
    yy, xx, u, v = coords()
    rng = np.random.default_rng(seed)

    d = fbm((H, W), rng, octaves=octaves, base=base)
    d = 1.0 - np.abs(d * 2 - 1)                      # billow into cauliflower heads
    d = d ** 1.25
    d = 0.72 * d + 0.28 * (1.0 - np.abs(fbm((H, W), rng, octaves=5, base=base * 3) * 2 - 1))

    # Bias the THRESHOLD with height (see the long note kept below), not the density.
    vbias = smoothstep(0.10, 0.82, v)
    lo = lo_top - (lo_top - lo_base) * vbias
    density = smoothstep(lo, lo + 0.20,
                         d * (1.0 + 0.10 * np.exp(-((u - 0.5) ** 2) / 0.18)))

    # ---- light-march toward the moon: the backlit rim ---------------------
    trans = np.ones((H, W))
    steps, reach = 22, 260.0
    for i in range(1, steps + 1):
        t = i / steps
        norm = reach / np.maximum(np.hypot(MX - xx, MY - yy), 1)
        sxp = xx + (MX - xx) * t * norm
        syp = yy + (MY - yy) * t * norm
        samp = ndimage.map_coordinates(
            density, [np.clip(syp, 0, H - 1), np.clip(sxp, 0, W - 1)], order=1)
        trans *= np.exp(-samp * 0.16)

    blurred = ndimage.gaussian_filter(d, 14)
    relief = np.clip((d - blurred) * 3.2, -1, 1)

    lit = (CLOUD_DARK[None, None, :]
           + MOONLIGHT[None, None, :] * (trans ** 1.15)[..., None] * 0.92
           + MOONLIGHT[None, None, :] * (relief * 0.18)[..., None]
           + MOONLIGHT[None, None, :] * ((1.0 - density) * 0.10)[..., None])
    lit = np.clip(lit, 0, 255) * dim

    # Alpha: the cloud density, scaled by this plane's opacity and faded toward the
    # left/right edges so that when the plane drifts sideways, no hard cloud edge
    # slides into view.
    fade = 1.0 - edge_fade * smoothstep(0.28, 0.5, np.abs(u - 0.5))
    alpha = np.clip(density * opacity * fade, 0, 1)

    rgba = np.zeros((H, W, 4), np.uint8)
    rgba[..., :3] = lit.astype(np.uint8)
    rgba[..., 3] = (alpha * 255).astype(np.uint8)
    return Image.fromarray(rgba, "RGBA")


# The height-bias reasoning, kept because it is easy to get wrong:
#   Multiplying the density by height drives the lower field straight to 1, and a
#   saturated density shades to one flat colour — a dead blue wash at the base. Lower
#   the THRESHOLD with height instead: more cloud low down, but the noise still varies
#   so the cauliflower structure survives. The billowed field's median is ~0.75, NOT
#   0.5 — folding (1 - |2n-1|) pushes the distribution up — so thresholds must sit
#   ABOVE that median or every pixel becomes cloud and the sky disappears.


def save(im, stem, quality):
    im.save(OUT / f"{stem}-2400.webp", "WEBP", quality=quality, method=6)
    small = im.resize((1200, 675), Image.LANCZOS)
    small.save(OUT / f"{stem}-1200.webp", "WEBP", quality=quality - 2, method=6)
    for w in (2400, 1200):
        f = f"{stem}-{w}.webp"
        print(f"  {f:<22} {(OUT / f).stat().st_size/1024:6.0f} KB")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", action="store_true")
    args = ap.parse_args()

    sky = build_sky()
    # Near plane: big, dense billows that rush past close to the camera.
    near = build_clouds(seed=7, lo_top=0.90, lo_base=0.60, octaves=7, base=3,
                        opacity=0.98, dim=0.9, edge_fade=0.55)
    # Far plane: a thin, fine veil high up that barely moves.
    far = build_clouds(seed=23, lo_top=1.02, lo_base=0.82, octaves=5, base=6,
                       opacity=0.62, dim=0.8, edge_fade=0.35)

    if args.preview:
        # Composite the three the way the browser will, for a quick look.
        base = sky.convert("RGBA")
        base.alpha_composite(far)
        base.alpha_composite(near)
        p = ROOT / "tools" / "shots" / "_night.png"
        base.convert("RGB").resize((1200, 675), Image.LANCZOS).save(p)
        print(f"preview -> {p}")
        return 0

    save(sky, "night-sky", 84)
    save(far, "night-far", 80)
    save(near, "night-near", 82)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
