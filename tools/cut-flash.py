"""Cut the tattoo-flash artwork into its individual pieces.

The sheet is one flat image; to make it LIVE, every element (wolf, tiger, sun,
gloves, chain, bolt, each star...) has to become its own object that can move,
parallax and react independently.

WHY THIS IS NOT JUST connected-components
-----------------------------------------
It was the obvious approach and it does not work here. The script's swashes are
DRAWN THROUGH the wolf, the gloves, the heart and the mace — they physically
touch, so even with zero dilation a single component swallows 71% of all the ink.
Colour separates the fused icons (red gloves, purple heart, orange tiger, blue
tiger) but only their FILLS: every icon's black outline sits in the achromatic
class, so a colour-only cut hands you fills with no linework.

So the major elements are claimed by hand-placed REGIONS — I can see where each
one is — and whatever ink is left over (the script itself, and every star, which
really is isolated) is auto-segmented by connectivity.

Consequence, accepted deliberately: where a swash crosses an icon's region, that
fragment of swash travels with the icon. Reassembled, the sheet is pixel-perfect;
scattered, a glove carries a scrap of flourish. That reads as torn-from-the-sheet,
and it is far better than icons with their outlines stripped off.

COLOUR IS PRESERVED. The art is ink on white and the site is warm-black, so the
linework would vanish on a dark page — the sheet is therefore mounted on PAPER
(see .flash__paper in flash.css) rather than recoloured. It is a tattoo flash
sheet; flash sheets live on paper.
"""

import argparse
import hashlib
import json
import random
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "images" / "flash"
MANIFEST = ROOT / "Assets" / "js" / "flash-manifest.json"

ALPHA_FLOOR = 30      # JPEG leaves ~3-25 of ringing around the ink; this clears it
DILATE = 2            # only enough to hold one drawing's strokes together
MIN_AREA = 120        # drop specks below this many ink pixels
# Do NOT downscale pieces. Every crop must keep the source's pixel grid: if one
# piece is resampled and its neighbour isn't, a line cut across the two lands on
# different sub-pixel grids and the join shows as a step.
MAX_WIDTH = 0

# Hand-placed regions, in pixels of the 977x1159 source.
#
# ONLY the elements welded into the script's component belong here. A region box
# cuts through ink, and a cut piece can never move relative to its neighbour
# without the severed line shearing — so a box is a cost, and it is only worth
# paying where connectivity cannot do the job.
#
# The sun, smiley, chain, bolt, red heart and "Collective" are deliberately ABSENT:
# connectivity already isolates them cleanly, which leaves them uncut and therefore
# free to float and lift on hover. Boxing them would have needlessly
# welded them to the sheet.
REGIONS = [
    ("wolf",       105, 243, 358, 487),
    ("tiger-head", 396, 250, 600, 425),
    ("tiger",      822, 375, 977, 745),
    ("gloves",     393, 620, 583, 782),
    ("heart-face", 596, 620, 720, 728),
    ("mace",       752, 730, 890, 828),
    ("biohazard",  282, 645, 352, 725),
    ("wordmark-2", 150, 838, 830, 940),   # "Creative"
]


# The linework colour. The art is black ink on white paper; on the night sky the
# black would simply be gone, so the achromatic ink is repainted. Warm gold picks
# up the sun and the smiley already in the drawing and glows against the deep blue.
LINE = np.array([255, 210, 74], np.float32)


def to_rgba(im: Image.Image) -> np.ndarray:
    """White background -> alpha, colour un-composited from white, black ink -> INK.

    `alpha = 255 - min(r,g,b)`: white -> 0, and any dark or saturated ink -> opaque.
    Then un-composite so the yellows and reds stay vivid instead of going milky at
    the antialiased edges.

    Then the KEY step. The art is black ink on white paper and the page is warm
    black, so with the paper gone every black line — the whole wolf, the whole
    script, every outline — would be invisible. Achromatic ink is therefore
    repainted in --ink. It works because alpha already carries the darkness: a
    black line is alpha 255 and goes solid white, a mid-grey wash is alpha ~127 and
    goes half-white. The tonal relationship inverts intact, so the wolf keeps its
    modelling instead of flattening into a silhouette.

    Saturated ink is left completely alone — every red, blue, yellow, orange and
    purple you drew is untouched.
    """
    rgb = np.asarray(im.convert("RGB")).astype(np.float32)
    a0 = np.clip(255.0 - rgb.min(axis=2), 0, 255)   # original darkness of the stroke
    safe = np.maximum(a0, 1e-6)[..., None]
    colour = np.clip((rgb - (255.0 - safe)) * (255.0 / safe), 0, 255)

    mx = colour.max(axis=2)
    mn = colour.min(axis=2)
    sat = np.where(mx > 8, (mx - mn) / np.maximum(mx, 1), 0)
    achromatic = sat < 0.30
    colour[achromatic] = LINE

    # THRESHOLD FIRST, THEN LIFT. Order is load-bearing.
    #
    # Un-compositing divides by the (tiny) alpha, so the faint JPEG noise in the
    # "white" margin explodes into fully saturated garbage. If a visibility lift runs
    # before the cut-off, it hauls that sub-threshold noise back above the floor and
    # the whole frame fills with fake ink — which is exactly what broke the cut.
    # So the ink mask is decided on the ORIGINAL alpha, and only real ink is lifted.
    ink = a0 >= ALPHA_FLOOR

    # ALPHA IS VISIBILITY ON A DARK PAGE. Alpha encodes how dark the stroke was, so
    # on white paper a mid-alpha pixel is grey shading; invert the page to near-black
    # and that same pixel is translucent gold over navy — i.e. gone. Much of this
    # drawing (the wolf's fur, the tiger's stripes, every hatch) sits below alpha 200,
    # so a gamma lift pulls those mid-tones toward solid while leaving the very lowest
    # as edge falloff, keeping the antialiasing smooth.
    a = np.where(
        achromatic,
        255.0 * np.clip(a0 / 255.0, 0, 1) ** 0.5,
        np.minimum(255.0, a0 * 1.5),   # marker fills are only ~195 opaque; solidify
    )
    a = np.where(ink, a, 0.0)          # background noise stays dead, lift or no lift

    out = np.zeros((*a.shape, 4), dtype=np.uint8)
    out[..., :3] = colour.astype(np.uint8)
    out[..., 3] = a.astype(np.uint8)
    return out, achromatic


def _arc(a, b, rng, offset, levels=5):
    """A jagged fractal filament from a to b (midpoint displacement)."""
    segs = [(np.array(a, float), np.array(b, float))]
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
        off *= 0.55
    return segs


# Electric arcs around the "Allure" script: a bright white-blue core over a blue halo.
ARC_CORE = np.array([236, 244, 255], np.float32)
ARC_GLOW = np.array([96, 156, 255], np.float32)


def make_arcs(smask, BW, BH, frames=3, per_frame=18):
    """Frames of lightning that jump across and hug the wordmark.

    Endpoints are sampled from the script's OWN ink (smask), so every arc grabs the
    real letters — it wraps the word instead of floating near it. A faint halo on the
    script edge adds the electric aura. Returns a list of RGBA images.
    """
    ys, xs = np.where(smask)
    if len(xs) == 0:
        return []
    pts = np.stack([xs, ys], 1).astype(np.float32)
    xmin, xmax = float(xs.min()), float(xs.max())
    span = max(1.0, xmax - xmin)

    halo = ndimage.gaussian_filter(
        ndimage.binary_dilation(smask, iterations=2).astype(np.float32), 4.0)

    out = []
    for fi in range(frames):
        rng = np.random.default_rng(100 + fi)
        limg = Image.new("L", (BW, BH), 0)
        ld = ImageDraw.Draw(limg)
        # STRATIFY the seed points across the word's full width, so the crackle runs
        # end to end — all the way to the final "e" — instead of piling up on the
        # denser left of the script where uniform sampling would land most arcs.
        band = span / per_frame * 1.6
        for j in range(per_frame):
            tx = xmin + (j + rng.uniform(0, 1)) / per_frame * span
            near = np.where(np.abs(pts[:, 0] - tx) < max(30.0, band))[0]
            if len(near) == 0:
                continue
            A = pts[rng.choice(near)]
            d = np.hypot(pts[:, 0] - A[0], pts[:, 1] - A[1])
            cand = np.where((d > 35) & (d < 150))[0]     # arc jumps a gap in the letters
            if len(cand) == 0:
                continue
            B = pts[rng.choice(cand)]
            for p, q in _arc(A, B, rng, offset=float(np.hypot(*(B - A))) * 0.16):
                ld.line([tuple(p), tuple(q)], fill=255, width=2)

        core = np.asarray(limg, np.float32) / 255.0
        tight = np.asarray(limg.filter(ImageFilter.GaussianBlur(1.5)), np.float32) / 255.0
        wide = np.asarray(limg.filter(ImageFilter.GaussianBlur(9)), np.float32) / 255.0
        core_a = np.clip(core + tight * 0.7, 0, 1)
        glow_a = np.clip(wide * 0.7 + halo * 0.32, 0, 1)
        alpha = np.clip(core_a * 0.95 + glow_a * 0.8, 0, 1)

        w = core_a[..., None]
        rgb = ARC_GLOW[None, None, :] * (1 - w) + ARC_CORE[None, None, :] * w
        img = np.zeros((BH, BW, 4), np.uint8)
        img[..., :3] = np.clip(rgb, 0, 255).astype(np.uint8)
        img[..., 3] = (alpha * 255).astype(np.uint8)
        out.append(Image.fromarray(img, "RGBA"))
    return out


def claim(rgba):
    """Named regions first, then connectivity for whatever is left."""
    ink = rgba[..., 3] >= ALPHA_FLOOR
    H, W = ink.shape
    taken = np.zeros_like(ink)
    pieces = []

    for name, x0, y0, x1, y1 in REGIONS:
        box = np.zeros_like(ink)
        box[y0:y1, x0:x1] = True
        m = ink & box & ~taken
        if m.sum() < MIN_AREA:
            print(f"  !! region '{name}' is empty — check its coordinates")
            continue
        taken |= m
        pieces.append({"name": name, "mask": m})

    # The leftovers: the script (one big component) and the stars (genuinely
    # isolated, which is why connectivity is right for exactly these).
    rest = ink & ~taken
    glued = ndimage.binary_dilation(rest, structure=np.ones((DILATE, DILATE), bool))
    labels, n = ndimage.label(glued)
    labels = labels * rest

    script = None
    orphans = np.zeros_like(ink)
    for idx in range(1, n + 1):
        m = labels == idx
        area = int(m.sum())
        if area < MIN_AREA:
            # Do NOT discard this. Sub-threshold leftovers are not all noise: when a
            # region box slices the swash, the offcut on the far side can land under
            # the speck threshold — and dropping it punches a visible hole in the
            # line. Every ink pixel must end up in exactly one piece or the sheet no
            # longer reassembles into the original.
            orphans |= m
            continue
        if area > 20000 and script is None:
            script = {"name": "script", "mask": m}
            pieces.append(script)
        else:
            pieces.append({"name": f"spark-{idx}", "mask": m})

    if script is not None:
        script["mask"] = script["mask"] | orphans
    elif orphans.any():
        pieces.append({"name": "orphans", "mask": orphans})

    # Fold split-off WORDMARK fragments back into the script. The tail of "Allure"
    # (its final letters — the "re") sits a hair off the main swash, so connectivity
    # peels it into its own component and it floats off on its own. That is why the end
    # of the word looked adrift. A sizeable leftover lying right against the script is a
    # letter, not a star, so merge it back — and iterate, because the letters chain one
    # to the next.
    if script is not None:
        merging = True
        while merging:
            merging = False
            reach = ndimage.binary_dilation(script["mask"], iterations=15)
            for p in list(pieces):
                if p is script or not p["name"].startswith("spark"):
                    continue
                if int(p["mask"].sum()) >= 1500 and bool((p["mask"] & reach).any()):
                    print(f"  merged wordmark fragment {p['name']} "
                          f"({int(p['mask'].sum())} px) into the script")
                    script["mask"] |= p["mask"]
                    pieces.remove(p)
                    merging = True

    # Which pieces were CUT THROUGH INK?
    #
    # This matters more than it sounds. Where a region boundary slices the script's
    # swash, that line is split across two images. They only look continuous while
    # they hold the exact same offset — so the moment those two pieces drift apart
    # (idle float, parallax at different depths, a hover lift) the line visibly
    # shears. A piece that is cut therefore cannot move relative to its neighbour.
    #
    # A piece is "welded" if live ink touches it just outside its own mask.
    for p in pieces:
        grown = ndimage.binary_dilation(p["mask"], structure=np.ones((3, 3), bool))
        touching = int((grown & ink & ~p["mask"]).sum())
        p["welded"] = touching > 60

    pieces.sort(key=lambda p: -int(p["mask"].sum()))
    return pieces, (H, W)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--review", action="store_true")
    ap.add_argument("--src", default="")
    args = ap.parse_args()

    src = Path(args.src) if args.src else next(
        (p for p in (ROOT / "images").glob("flash.*")
         if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}), None
    )
    if not src or not src.exists():
        print("no artwork found at images/flash.*", file=sys.stderr)
        return 1

    im = Image.open(src)
    rgba, achro = to_rgba(im)
    pieces, (H, W) = claim(rgba)
    print(f"{src.name}: {W}x{H} -> {len(pieces)} pieces\n")

    if args.review:
        sheet = Image.new("RGB", (W, H), (250, 246, 240))
        art = Image.fromarray(rgba)
        sheet.paste(art, (0, 0), art)
        d = ImageDraw.Draw(sheet)
        for p in pieces:
            ys, xs = np.where(p["mask"])
            d.rectangle([xs.min(), ys.min(), xs.max(), ys.max()],
                        outline=(232, 65, 44), width=2)
            if not p["name"].startswith("spark"):
                d.text((xs.min() + 3, ys.min() + 2), p["name"], fill=(20, 20, 20))
        out = ROOT / "tools" / "shots" / "_flash-review.png"
        sheet.save(out)
        print(f"review -> {out}")
        for p in pieces[:16]:
            print(f"  {p['name']:<14} {int(p['mask'].sum()):>7} px")
        return 0

    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.webp"):
        old.unlink()

    # Crop the coordinate system to the INK, not the file. The source has ~20% blank
    # margin above and below the drawing; reproduce the file's aspect ratio and you
    # faithfully reproduce that dead space on the page too. Positions below are
    # therefore expressed relative to the ink's own bounding box.
    ink = rgba[..., 3] >= ALPHA_FLOOR
    iys, ixs = np.where(ink)
    PAD = 10
    bx0 = max(0, int(ixs.min()) - PAD)
    by0 = max(0, int(iys.min()) - PAD)
    bx1 = min(W, int(ixs.max()) + 1 + PAD)
    by1 = min(H, int(iys.max()) + 1 + PAD)
    BW, BH = bx1 - bx0, by1 - by0
    print(f"  ink box {BW}x{BH} (source {W}x{H} — trimmed "
          f"{100 - BW*BH/(W*H)*100:.0f}% dead margin)\n")

    # THE STICKER HALO. One art-shaped dark backing behind the whole drawing — and
    # the ONLY layer behind it. No paper, no keyline: the drawing is gold-and-colour
    # ink floating on the night sky, separated from it by this soft dark pad alone.
    #
    # Take the union of all ink, dilate it into a solid mass, blur it soft, lay it
    # down once as a near-black pad. Every gold line reads against dark, the clouds
    # still show in the gaps and around the edges, and because it is a single
    # silhouette there are no per-piece seams to reveal.
    ink_box = ink[by0:by1, bx0:bx1]
    solid = ndimage.binary_dilation(ink_box, iterations=7)
    halo = ndimage.gaussian_filter(solid.astype(np.float32), 7.0)
    halo = np.clip(halo * 1.6, 0, 1)               # firm core, feathered rim
    back = np.zeros((BH, BW, 4), np.uint8)
    back[..., :3] = (6, 9, 18)                      # near-black, faintly blue
    back[..., 3] = (halo * 235).astype(np.uint8)
    Image.fromarray(back, "RGBA").save(OUT / "backing.webp", "WEBP",
                                       quality=88, method=6, exact=True)
    print(f"  backing halo -> {(OUT/'backing.webp').stat().st_size/1024:.0f} KB")

    # LIGHTNING ON THE WORDMARK. Electric arcs generated from the "Allure" script's
    # own ink so they wrap the exact letters; three frames the CSS cross-fades so the
    # electricity dances over the word (smoothly — never a strobe). On top of the art.
    arc_frames = 0
    script = next((p for p in pieces if p["name"] == "script"), None)
    if script is not None:
        smask = script["mask"][by0:by1, bx0:bx1]
        for i, im in enumerate(make_arcs(smask, BW, BH), start=1):
            im.save(OUT / f"arc-{i}.webp", "WEBP", quality=84, method=6, exact=True)
            arc_frames = i
        print(f"  wordmark lightning -> {arc_frames} frames")

    # Cut each element onto its own transparent canvas — one image per piece, so each
    # can float, lift and parallax independently. Each piece is a rectangle;
    # where they abut, their bounding boxes read as faint seams — the torn-from-the-
    # sheet "boxes" that make the artwork feel alive.
    manifest = []
    for i, p in enumerate(pieces):
        m = p["mask"]
        ys, xs = np.where(m)
        x0, x1 = int(xs.min()), int(xs.max()) + 1
        y0, y1 = int(ys.min()), int(ys.max()) + 1

        cut = rgba[y0:y1, x0:x1].copy()
        cut[~m[y0:y1, x0:x1]] = 0          # nothing but this piece's own ink

        img = Image.fromarray(cut, "RGBA")
        if MAX_WIDTH and img.width > MAX_WIDTH:
            img = img.resize((MAX_WIDTH, round(img.height * MAX_WIDTH / img.width)),
                             Image.LANCZOS)

        name = f"{i:02d}-{p['name']}.webp"
        # LOSSLESS. Lossy WebP rings around an alpha edge, painting a faint bright
        # rectangle around every piece's bounding box.
        img.save(OUT / name, "WEBP", lossless=True, method=6, exact=True)

        manifest.append({
            "name": p["name"],
            "src": f"images/flash/{name}",
            "x": round((x0 - bx0) / BW * 100, 3),
            "y": round((y0 - by0) / BH * 100, 3),
            "w": round((x1 - x0) / BW * 100, 3),
            "area": int(m.sum()),
            "welded": bool(p["welded"]),
        })

    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps({"sheet": {"w": BW, "h": BH}, "pieces": manifest},
                                   indent=1), encoding="utf-8")

    kb = sum((OUT / Path(m["src"]).name).stat().st_size for m in manifest) / 1024
    print(f"{len(manifest)} pieces -> {OUT}  ({kb:.0f} KB)")
    inject(manifest, BW, BH, arc_frames)
    return 0


def inject(manifest, W, H, arc_frames=0):
    """Write the pieces into index.html between the FLASH markers.

    Positions live in the markup, so the sheet is the finished artwork with CSS alone
    — no JS, no fetch, no flash of an unassembled image. flash.js only adds the
    scatter/assemble/parallax life on top.
    """
    rng = random.Random(11)   # fixed seed: idle timings must not churn the diff
    rows = []
    for m in manifest:
        dur = round(rng.uniform(5.5, 11.0), 1)
        delay = round(-rng.uniform(0, 8), 1)      # negative: start mid-loop, so
        wob = round(rng.uniform(-2.4, 2.4), 1)    # nothing moves in lockstep
        fx = round(rng.uniform(-4, 4), 1)
        fy = round(rng.uniform(-8, -2), 1)
        rot = round(rng.uniform(-7, 7), 1)
        cls = "fl-art"

        # A WELDED piece shares a cut line with the script — the swash is drawn straight
        # through the wolf, the gloves, the heart and the mace, so those strokes are
        # split across two images. They may fly in and out (mid-flight nobody can see a
        # join), but at REST they must hold the identical offset or the severed line
        # visibly shears. So: no float, no wobble, no rotation.
        if m.get("welded"):
            cls = "fl-art fl-art--locked"
            dur = delay = wob = fx = fy = rot = 0
        weld = " data-welded" if m.get("welded") else ""

        rows.append(
            f'                <span class="fl-slot{weld}" data-area="{m["area"]}"\n'
            f'                    style="--x:{m["x"]}%;--y:{m["y"]}%;--w:{m["w"]}%;--rot:{rot}deg">\n'
            f'                    <span class="fl-in"><span class="fl-hov">\n'
            f'                        <img class="{cls}" src="{m["src"]}" alt="" loading="lazy" decoding="async"\n'
            f'                            style="--dur:{dur}s;--del:{delay}s;--wob:{wob}deg;'
            f'--fx:{fx}px;--fy:{fy}px">\n'
            f'                    </span></span>\n'
            f'                </span>'
        )

    page = ROOT / "index.html"
    t = page.read_text(encoding="utf-8")
    start, end = "<!-- FLASH:START -->", "<!-- FLASH:END -->"
    if start not in t or end not in t:
        print("\n!! index.html has no FLASH markers — nothing injected.", file=sys.stderr)
        return

    # These regenerate under the SAME filenames every run, so a browser (esp. Live
    # Server) will serve a stale cached copy and never show the new art. Append a short
    # content hash as ?v= — the URL changes only when the bytes do, so a plain reload
    # always fetches the current image and identical rebuilds cause no diff churn.
    def bust(rel):
        f = ROOT / rel
        if not f.exists():
            return rel
        h = hashlib.md5(f.read_bytes()).hexdigest()[:8]
        return f"{rel}?v={h}"

    # The dark halo, first in source order so it paints behind every piece.
    layers = (
        f'                <img class="fl-under fl-under--backing"'
        f' src="{bust("images/flash/backing.webp")}" alt="" aria-hidden="true"'
        f' loading="lazy" decoding="async">'
    )

    # The wordmark lightning goes LAST, so it crackles on top of every piece.
    over = "\n".join(
        f'                <img class="fl-arc fl-arc--{i}" src="images/flash/arc-{i}.webp"'
        f' alt="" aria-hidden="true" loading="lazy" decoding="async">'
        for i in range(1, arc_frames + 1)
    )

    head, rest = t.split(start, 1)
    _, tail = rest.split(end, 1)
    t = (f"{head}{start}\n{layers}\n" + "\n".join(rows)
         + (f"\n{over}" if over else "")
         + f"\n                {end}{tail}")
    t = re.sub(r"--sheet-ratio:\s*[^;\"]+", f"--sheet-ratio: {W} / {H}", t)
    page.write_text(t, encoding="utf-8")
    print(f"injected {len(manifest)} pieces into index.html (ratio {W}/{H})")


if __name__ == "__main__":
    raise SystemExit(main())
