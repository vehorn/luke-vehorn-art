#!/usr/bin/env python3
"""Make web-ready images from Luke's originals.

Originals never go in the repo. Point --src at the folder that holds them
(the same layout as "Luke Vehorn Artwork" on Luke's Mac, plus the process
and studio photos) and this writes sized WebP files (and one JPEG per piece
for sharing previews and Pinterest) into assets/img, and a manifest at
data/images.json that the page builder reads.

    python3 tools/images.py --src "/path/to/originals"
"""
import argparse, io, json, os, shutil
from pathlib import Path
from PIL import Image, ImageCms, ImageOps

ROOT = Path(__file__).resolve().parent.parent
WORK_WIDTHS = [480, 960, 1400]
PROCESS_WIDTHS = [700, 1400]
WOODBLOCK_SHEET_BOXES = [  # panels on "Woodblock Print Process.jpg", in step order
    (808, 79, 1069, 428), (1132, 77, 1597, 425),
    (77, 564, 543, 914), (606, 565, 1070, 914), (1131, 565, 1597, 915),
    (79, 1057, 543, 1406), (604, 1057, 1070, 1406), (1131, 1057, 1596, 1405),
    (76, 1552, 541, 1901), (606, 1552, 868, 1902),
]
SRGB = ImageCms.createProfile("sRGB")


def load(path):
    im = Image.open(path)
    im = ImageOps.exif_transpose(im)
    icc = im.info.get("icc_profile")
    if icc and im.mode in ("RGB", "RGBA", "CMYK"):
        try:
            src = ImageCms.ImageCmsProfile(io.BytesIO(icc))
            im = ImageCms.profileToProfile(im, src, SRGB, outputMode="RGB")
        except Exception:
            pass
    if im.mode not in ("RGB", "L"):
        im = im.convert("RGB")
    return im


def save_set(im, out_dir, base, widths, jpg_width=1000, quality=80):
    out_dir.mkdir(parents=True, exist_ok=True)
    made = []
    use = [w for w in widths if w < im.width]
    top = min(im.width, widths[-1])
    if not use or top > use[-1] * 1.2:
        use.append(top)
    for w in use:
        q = quality if w <= 960 else quality - 6
        r = im if w == im.width else im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
        r.save(out_dir / f"{base}-{w}.webp", "WEBP", quality=q, method=6)
        made.append(w)
    jpg = None
    if jpg_width:
        jw = min(im.width, jpg_width)
        r = im if jw == im.width else im.resize((jw, round(im.height * jw / im.width)), Image.LANCZOS)
        r.convert("RGB").save(out_dir / f"{base}.jpg", "JPEG", quality=80, optimize=True, progressive=True)
        jpg = f"{base}.jpg"
    return {"widths": made, "w": im.width, "h": im.height, "jpg": jpg}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True, help="folder holding the original images")
    a = ap.parse_args()
    src = Path(a.src)
    art = src / "Luke Vehorn Artwork" if (src / "Luke Vehorn Artwork").exists() else src
    data = json.loads((ROOT / "data/works.json").read_text())
    manifest = {"work": {}, "process": {}, "studio": {}}
    for d in ("work", "process", "studio"):  # start clean so renamed images don't linger
        shutil.rmtree(ROOT / "assets/img" / d, ignore_errors=True)

    for w in data["works"]:
        im = load(art / w["src"])
        if w.get("trim"):  # white margins around the photo: [left, top, right, bottom] px
            l, t, r, b = w["trim"]
            im = im.crop((l, t, im.width - r, im.height - b))
        manifest["work"][w["slug"]] = save_set(im, ROOT / "assets/img/work", f"luke-vehorn-{w['slug']}", WORK_WIDTHS)

    for n in range(1, 12):
        p = next(src.glob(f"Luke_Vehorn_Intaglio_Mezzotint_Step_{n}.*"))
        manifest["process"][f"mezzotint-{n:02d}"] = save_set(load(p), ROOT / "assets/img/process", f"mezzotint-{n:02d}", PROCESS_WIDTHS, jpg_width=None)

    sheet = load(next(src.glob("Woodblock*Process.jpg")))
    for i, (x0, y0, x1, y1) in enumerate(WOODBLOCK_SHEET_BOXES, 1):
        crop = sheet.crop((x0 + 3, y0 + 3, x1 - 3, y1 - 3))
        manifest["process"][f"woodblock-{i:02d}"] = save_set(crop, ROOT / "assets/img/process", f"woodblock-{i:02d}", PROCESS_WIDTHS, jpg_width=None, quality=86)

    studio = load(next(src.glob("Luke_Vehorn_Studio.*")))
    manifest["studio"]["press"] = save_set(studio, ROOT / "assets/img/studio", "luke-vehorn-studio-press", [960, 1600])

    (ROOT / "data/images.json").write_text(json.dumps(manifest, indent=1) + "\n")
    print("images:", sum(1 for _ in (ROOT / "assets/img").rglob("*.*")))


if __name__ == "__main__":
    main()
