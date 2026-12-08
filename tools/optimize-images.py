"""Generate web-ready derivatives of the photo library.

Originals in images/ are masters and are never modified. Derivatives land in
images/opt/ as <stem>-<width>.webp plus a <stem>-lqip.jpg placeholder used for
the blur-up reveal on the Work covers.
"""

import sys
from pathlib import Path

from PIL import Image, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "images"
OUT = SRC / "opt"

WIDTHS = (2000, 1200, 700)
QUALITY = 78
LQIP_WIDTH = 20

SKIP = {"ALLURE_G.PNG", "silhouette_transparent.png", "tv.png"}


def derivatives(path: Path) -> list[Path]:
    return [OUT / f"{path.stem}-{w}.webp" for w in WIDTHS] + [
        OUT / f"{path.stem}-lqip.jpg"
    ]


def process(path: Path) -> tuple[int, int]:
    """Return (bytes_in, bytes_out) for one source image."""
    with Image.open(path) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")

        for width in WIDTHS:
            target = OUT / f"{path.stem}-{width}.webp"
            # Never upscale: a 700px master should not become a fake 2000px file.
            scale = min(width / im.width, 1.0)
            size = (round(im.width * scale), round(im.height * scale))
            im.resize(size, Image.LANCZOS).save(
                target, "WEBP", quality=QUALITY, method=6
            )

        lqip = im.resize(
            (LQIP_WIDTH, max(1, round(im.height * LQIP_WIDTH / im.width))),
            Image.LANCZOS,
        ).filter(ImageFilter.GaussianBlur(1))
        lqip.save(OUT / f"{path.stem}-lqip.jpg", "JPEG", quality=40)

    out_bytes = sum(p.stat().st_size for p in derivatives(path))
    return path.stat().st_size, out_bytes


def main() -> int:
    if not SRC.is_dir():
        print(f"missing source dir: {SRC}", file=sys.stderr)
        return 1

    OUT.mkdir(exist_ok=True)
    sources = sorted(
        p
        for p in SRC.iterdir()
        if p.is_file()
        and p.suffix.lower() in {".jpg", ".jpeg", ".png"}
        and p.name not in SKIP
    )

    total_in = total_out = 0
    for path in sources:
        try:
            size_in, size_out = process(path)
        except OSError as exc:
            print(f"  !! {path.name}: {exc}", file=sys.stderr)
            continue
        total_in += size_in
        total_out += size_out
        print(f"  {path.name:<28} {size_in/1e6:7.1f} MB -> {size_out/1e6:5.2f} MB")

    mb = 1e6
    print(f"\n{len(sources)} images: {total_in/mb:.0f} MB -> {total_out/mb:.1f} MB")
    if total_in:
        print(f"reduction: {100 * (1 - total_out / total_in):.1f}%")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
