"""Packs the raw renders of make_3d_assets.py into small WebP sheets + assets.json in autoposter/assets3d/."""
import json
import os
import sys
from pathlib import Path

from PIL import Image

RAW = Path(os.environ.get("RAW3D", "/tmp/raw3d"))
OUT = Path(__file__).resolve().parents[1] / "autoposter" / "assets3d"
SCALE = 0.8
COLS = 4


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    loops = json.loads((RAW / "loops.json").read_text())
    W, H = loops["size"]
    w, h = int(W * SCALE), int(H * SCALE)

    def sc(d):
        return {k: (round(v * SCALE, 1) if k in ("x", "y", "r") else v) for k, v in d.items()}
    meta = {"size": [w, h], "cols": COLS, "fps": loops["fps"], "feet_y": round(loops["feet_y"] * SCALE, 1),
            "px_per_unit": round(H * SCALE / 4.05, 2), "loops": {}, "hair": {}, "rooms": {}}
    for loop, frames in loops["loops"].items():
        n = len(frames)
        rows = (n + COLS - 1) // COLS
        for kind, suffix in (("loop", ""), ("mask", "_m")):
            sheet = Image.new("RGBA", (w * COLS, h * rows), (0, 0, 0, 0))
            for i in range(n):
                im = Image.open(RAW / loop / f"{i:02d}{suffix}.png").convert("RGBA").resize((w, h), Image.LANCZOS)
                sheet.paste(im, ((i % COLS) * w, (i // COLS) * h))
            sheet.save(OUT / f"{kind}_{loop}.webp", quality=90 if kind == "loop" else 85, method=6)
        meta["loops"][loop] = [sc(f) for f in frames]
    if (RAW / "hair.json").exists():
        hair = json.loads((RAW / "hair.json").read_text())
        names = sorted(hair)
        hcols = 6
        rows = (len(names) + hcols - 1) // hcols
        sheet = Image.new("RGBA", (w * hcols, h * rows), (0, 0, 0, 0))
        for i, name in enumerate(names):
            im = Image.open(RAW / "hair" / f"{name}.png").convert("RGBA").resize((w, h), Image.LANCZOS)
            sheet.paste(im, ((i % hcols) * w, (i // hcols) * h))
            meta["hair"][name] = dict(sc(hair[name]), index=i)
        sheet.save(OUT / "hair.webp", quality=90, method=6)
        meta["hair_cols"] = hcols
    if (RAW / "props.json").exists():
        for kind, info in json.loads((RAW / "props.json").read_text()).items():
            im = Image.open(RAW / "props" / f"{kind}.png").convert("RGBA")
            box = im.getbbox()
            im = im.crop(box)
            im.thumbnail((520, 520), Image.LANCZOS)
            im.save(OUT / f"prop_{kind}.webp", quality=90, method=6)
            meta.setdefault("props", {})[kind] = info
    if (RAW / "rooms.json").exists():
        rooms = json.loads((RAW / "rooms.json").read_text())
        for key, info in rooms.items():
            Image.open(RAW / "rooms" / f"{key}.png").convert("RGB").save(OUT / f"room_{key}.jpg", quality=88)
            meta["rooms"][key] = info
    (OUT / "assets.json").write_text(json.dumps(meta))
    total = sum(f.stat().st_size for f in OUT.iterdir())
    print(f"packed {len(list(OUT.iterdir()))} files, {total / 1e6:.1f} MB")


if __name__ == "__main__":
    sys.exit(main())
