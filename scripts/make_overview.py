"""Build examples/overview.png: a labelled grid of example builds, plus an optional "Same prompt, different providers" row.

    python scripts/make_overview.py                                   # the example grid only
    python scripts/make_overview.py runs/<time>-providers-<prompt>/   # also add the providers row

Needs Pillow only. Tiles come from examples/<slug>/ (final_home.png, result.json); the two gemini-4-hydrogen 60-piece tiles
come from the local, git-ignored runs/ folder and are skipped if it is not there. A providers folder holds one subfolder per model, each
with final_home.png and result.json; if the folder is absent or empty the row is left out. Tiles whose prompt matches a word in
the git-ignored .blocked_terms file (third-party characters) are never drawn.
"""

from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "examples" / "overview.png"
COLS, TILE, CAP_H, GAP, HEAD_H, WIDTH = 6, 380, 74, 8, 56, 2400
def _blocked() -> tuple[str, ...]:
    """Prompt words that keep a tile out of the picture (third-party characters), one per line in the git-ignored .blocked_terms."""
    f = ROOT / ".blocked_terms"
    return tuple(t.strip().lower() for t in f.read_text().splitlines() if t.strip()) if f.exists() else ()


BLOCKED = _blocked()

# (title, [(label, examples slug or runs glob)]) in reading order
ROWS = [
    ("Small builds, about 30 to 60 pieces", [
        ("Duck", "examples/duck"), ("Red mushroom", "examples/red-mushroom"),
        ("Castle", "examples/castle-60"), ("Castle", "runs/20261212-114456-*"),
        ("Pirate ship", "examples/pirate-ship-60"), ("Pirate ship", "runs/20261212-113552-*")]),
    ("Larger builds, 150 to 1,000 pieces", [
        ("Castle", "examples/castle-150"), ("Pirate ship", "examples/pirate-ship-150"),
        ("Pirate ship, by sections", "examples/pirate-ship-150-by-sections"),
        ("Castle", "examples/castle-400"), ("Pirate ship", "examples/pirate-ship-400"),
        ("Galleon", "examples/galleon-1000")]),
]


def font(size: int, bold: bool = False) -> ImageFont.ImageFont:
    for name in (("Helvetica.ttc", "Arial Bold.ttf", "DejaVuSans-Bold.ttf") if bold else ("Helvetica.ttc", "Arial.ttf", "DejaVuSans.ttf")):
        for d in ("/System/Library/Fonts/", "/Library/Fonts/", "/usr/share/fonts/truetype/dejavu/", ""):
            try:
                return ImageFont.truetype(d + name, size)
            except OSError:
                continue
    return ImageFont.load_default(size)


def find(spec: str) -> Path | None:
    hits = sorted(glob.glob(str(ROOT / spec)))
    return Path(hits[0]) if hits else None


def load_tile(folder: Path):
    """(image, model, pieces, cost) for a run folder, or None if it has no render, or is blocked."""
    png, res = folder / "final_home.png", folder / "result.json"
    if not (png.exists() and res.exists()):
        return None
    r = json.loads(res.read_text())
    if any(b in str(r.get("prompt", "")).lower() for b in BLOCKED):
        return None
    im = Image.open(png).convert("RGB")
    box = ImageOps.invert(im.convert("L")).point(lambda v: 255 if v > 12 else 0).getbbox()
    if box:
        im = im.crop(box)
    return im, str(r.get("model", "")).split(":")[-1], r.get("parts"), r.get("est_cost_usd")


def draw_tile(canvas: Image.Image, d: ImageDraw.ImageDraw, x: int, y: int, label: str, t) -> None:
    im, model, parts, cost = t
    im.thumbnail((TILE - 20, TILE - 20))
    canvas.paste(im, (x + (TILE - im.width) // 2, y + (TILE - im.height) // 2))
    d.text((x + TILE // 2, y + TILE + 8), label, font=font(24, True), fill=(20, 20, 20), anchor="mt")
    c = f"${cost:.2f}" if isinstance(cost, (int, float)) else "cost n/a"
    p = f"{parts:,} pieces" if parts else "no valid build"
    d.text((x + TILE // 2, y + TILE + 38), f"{model}  ·  {p}  ·  {c}", font=font(19), fill=(90, 90, 90), anchor="mt")


def main(argv: list[str]) -> int:
    rows = [(title, [(lab, t) for lab, spec in items if (f := find(spec)) and (t := load_tile(f))]) for title, items in ROWS]
    prov = []
    if argv:
        pdir = Path(argv[0])
        for sub in sorted(p for p in pdir.glob("*") if p.is_dir()) if pdir.is_dir() else []:
            if t := load_tile(sub):
                prov.append((sub.name, t))
    if prov:
        rows.append(("Same prompt, different providers", prov))
    rows = [(title, tiles) for title, tiles in rows if tiles]
    if not rows:
        print("nothing to draw", file=sys.stderr)
        return 1
    tile_rows = [(title, [tiles[i:i + COLS] for i in range(0, len(tiles), COLS)]) for title, tiles in rows]
    n_lines = sum(len(lines) for _, lines in tile_rows)
    height = sum(HEAD_H for _ in tile_rows) + n_lines * (TILE + CAP_H + GAP) + 30
    canvas = Image.new("RGB", (WIDTH, height), "white")
    d = ImageDraw.Draw(canvas)
    pitch = WIDTH // COLS
    y = 10
    for k, (title, lines) in enumerate(tile_rows):
        if k:
            d.line([(40, y - 12), (WIDTH - 40, y - 12)], fill=(190, 190, 190), width=2)
        d.text((40, y + 10), title, font=font(32, True), fill=(0, 0, 0))
        y += HEAD_H
        for line in lines:
            for i, (label, t) in enumerate(line):
                draw_tile(canvas, d, i * pitch + (pitch - TILE) // 2, y, label, t)
            y += TILE + CAP_H + GAP
    OUT.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(OUT, optimize=True)
    if OUT.stat().st_size > 600_000:
        canvas.quantize(128).save(OUT, optimize=True)
    print(f"{OUT} {canvas.size[0]}x{canvas.size[1]} {OUT.stat().st_size // 1024} KB, rows: " + ", ".join(f"{t} ({sum(map(len, rows_))})" for t, rows_ in tile_rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
