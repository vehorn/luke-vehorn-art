#!/usr/bin/env python3
"""Build a true-size 3D model (.glb) of every work, for "See it on your wall".

Paintings are stretched canvases 1.5 in deep with the picture on the front and
edges in the colour of the picture's border. Prints sit in a 0.85 in oak frame
with a white mat (3.5 in, or 2.5 in for sheets 20 in or taller), like the
Viewing Room. Units are metres; the back of each model is at z = 0 and it faces
+z, which is what wall placement in AR expects.

Usage: python3 tools/models.py   (reads data/works.json and assets/img/work/*.jpg)
"""
import json
import struct
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets/models"
IN = 0.0254


def srgb_to_linear(c):
    c = c / 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def edge_colour(path):
    im = Image.open(path).convert("RGB").resize((16, 16))
    px = [im.getpixel((x, y)) for y in range(16) for x in range(16) if x < 2 or x > 13 or y < 2 or y > 13]
    avg = [sum(p[i] for p in px) / len(px) * 0.92 for i in range(3)]
    return [srgb_to_linear(v) for v in avg] + [1.0]


class Mesh:
    """Collects triangles per material, then writes one glTF primitive per material."""

    def __init__(self):
        self.parts = {}

    def quad(self, mat, corners, normal, uvs=None):
        p = self.parts.setdefault(mat, {"pos": [], "nrm": [], "uv": [], "idx": []})
        base = len(p["pos"])
        uvs = uvs or [(0, 1), (1, 1), (1, 0), (0, 0)]   # glTF: v = 0 is the top of the image
        for c, uv in zip(corners, uvs):
            p["pos"].append(c); p["nrm"].append(normal); p["uv"].append(uv)
        p["idx"] += [base, base + 1, base + 2, base, base + 2, base + 3]

    def box(self, mat, x0, x1, y0, y1, z0, z1, faces="+x-x+y-y+z-z"):
        if "+z" in faces: self.quad(mat, [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], (0, 0, 1))
        if "-z" in faces: self.quad(mat, [(x1, y0, z0), (x0, y0, z0), (x0, y1, z0), (x1, y1, z0)], (0, 0, -1))
        if "+x" in faces: self.quad(mat, [(x1, y0, z1), (x1, y0, z0), (x1, y1, z0), (x1, y1, z1)], (1, 0, 0))
        if "-x" in faces: self.quad(mat, [(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)], (-1, 0, 0))
        if "+y" in faces: self.quad(mat, [(x0, y1, z1), (x1, y1, z1), (x1, y1, z0), (x0, y1, z0)], (0, 1, 0))
        if "-y" in faces: self.quad(mat, [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], (0, -1, 0))


def write_glb(path, mesh, materials, jpeg_bytes, name):
    bin_ = bytearray()
    views, accessors, prims = [], [], []

    def add_view(data, target=None):
        while len(bin_) % 4:
            bin_.append(0)
        off = len(bin_); bin_.extend(data)
        v = {"buffer": 0, "byteOffset": off, "byteLength": len(data)}
        if target: v["target"] = target
        views.append(v)
        return len(views) - 1

    mat_index = {m: i for i, m in enumerate(materials)}
    for mat, p in mesh.parts.items():
        pos = b"".join(struct.pack("<3f", *v) for v in p["pos"])
        nrm = b"".join(struct.pack("<3f", *v) for v in p["nrm"])
        uv = b"".join(struct.pack("<2f", *v) for v in p["uv"])
        idx = b"".join(struct.pack("<H", i) for i in p["idx"])
        xs, ys, zs = zip(*p["pos"])
        a = len(accessors)
        accessors += [
            {"bufferView": add_view(pos, 34962), "componentType": 5126, "count": len(p["pos"]), "type": "VEC3",
             "min": [min(xs), min(ys), min(zs)], "max": [max(xs), max(ys), max(zs)]},
            {"bufferView": add_view(nrm, 34962), "componentType": 5126, "count": len(p["nrm"]), "type": "VEC3"},
            {"bufferView": add_view(uv, 34962), "componentType": 5126, "count": len(p["uv"]), "type": "VEC2"},
            {"bufferView": add_view(idx, 34963), "componentType": 5123, "count": len(p["idx"]), "type": "SCALAR"},
        ]
        prims.append({"attributes": {"POSITION": a, "NORMAL": a + 1, "TEXCOORD_0": a + 2}, "indices": a + 3, "material": mat_index[mat]})

    img_view = add_view(jpeg_bytes)
    mats = []
    for m in materials:
        spec = materials[m]
        pbr = {"metallicFactor": 0.0, "roughnessFactor": spec.get("rough", 0.85)}
        if spec.get("texture"):
            pbr["baseColorTexture"] = {"index": 0}
        else:
            pbr["baseColorFactor"] = spec["colour"]
        mats.append({"name": m, "pbrMetallicRoughness": pbr})
    gltf = {
        "asset": {"version": "2.0", "generator": "lukevehorn.com tools/models.py"},
        "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0, "name": name}],
        "meshes": [{"name": name, "primitives": prims}],
        "materials": mats,
        "textures": [{"source": 0, "sampler": 0}],
        "samplers": [{"magFilter": 9729, "minFilter": 9987, "wrapS": 33071, "wrapT": 33071}],
        "images": [{"bufferView": img_view, "mimeType": "image/jpeg"}],
        "accessors": accessors, "bufferViews": views,
        "buffers": [{"byteLength": 0}],
    }
    while len(bin_) % 4:
        bin_.append(0)
    gltf["buffers"][0]["byteLength"] = len(bin_)
    js = json.dumps(gltf, separators=(",", ":")).encode()
    js += b" " * ((4 - len(js) % 4) % 4)
    total = 12 + 8 + len(js) + 8 + len(bin_)
    with open(path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, total))
        f.write(struct.pack("<I4s", len(js), b"JSON")); f.write(js)
        f.write(struct.pack("<I4s", len(bin_), b"BIN\x00")); f.write(bin_)


def build(w, img_meta):
    jpg = ROOT / "assets/img/work" / img_meta["jpg"]
    iw, ih = w["w"] * IN, w["h"] * IN
    m = Mesh()
    if w["medium"] == "painting":
        d = 1.5 * IN
        m.quad("art", [(-iw / 2, -ih / 2, d), (iw / 2, -ih / 2, d), (iw / 2, ih / 2, d), (-iw / 2, ih / 2, d)], (0, 0, 1))
        m.box("edge", -iw / 2, iw / 2, -ih / 2, ih / 2, 0, d, faces="+x-x+y-y-z")
        materials = {"art": {"texture": True, "rough": 0.7}, "edge": {"colour": edge_colour(jpg)}}
    else:
        mat = (3.5 if w["h"] < 20 else 2.5) * IN
        fr, d = 0.85 * IN, 1.1 * IN
        fw, fh = iw + 2 * (mat + fr), ih + 2 * (mat + fr)
        x0, x1, y0, y1 = -fw / 2, fw / 2, -fh / 2, fh / 2
        m.box("oak", x0, x1, y1 - fr, y1, 0, d)
        m.box("oak", x0, x1, y0, y0 + fr, 0, d)
        m.box("oak", x0, x0 + fr, y0 + fr, y1 - fr, 0, d)
        m.box("oak", x1 - fr, x1, y0 + fr, y1 - fr, 0, d)
        z = d - 0.012
        m.quad("mat", [(x0 + fr, y0 + fr, z - 0.001), (x1 - fr, y0 + fr, z - 0.001), (x1 - fr, y1 - fr, z - 0.001), (x0 + fr, y1 - fr, z - 0.001)], (0, 0, 1))
        m.quad("art", [(-iw / 2, -ih / 2, z), (iw / 2, -ih / 2, z), (iw / 2, ih / 2, z), (-iw / 2, ih / 2, z)], (0, 0, 1))
        m.quad("mat", [(x1, y0, 0), (x0, y0, 0), (x0, y1, 0), (x1, y1, 0)], (0, 0, -1))
        materials = {"art": {"texture": True, "rough": 0.9}, "mat": {"colour": [0.92, 0.91, 0.87, 1.0]},
                     "oak": {"colour": [0.552, 0.366, 0.191, 1.0], "rough": 0.6}}
    OUT.mkdir(parents=True, exist_ok=True)
    out = OUT / f"{w['slug']}.glb"
    write_glb(out, m, materials, jpg.read_bytes(), w["title"])
    return out


def main():
    works = json.loads((ROOT / "data/works.json").read_text())["works"]
    imgs = json.loads((ROOT / "data/images.json").read_text())["work"]
    for f in OUT.glob("*.glb"):
        f.unlink()
    total = 0
    for w in works:
        if not w.get("h") or not w.get("w"):
            continue
        out = build(w, imgs[w["slug"]])
        total += out.stat().st_size
    print(f"{len(list(OUT.glob('*.glb')))} models, {total / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
