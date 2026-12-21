"""Portable Lucia Classic export. Only the reference rest rig is reused."""
from pathlib import Path
import struct

import numpy as np
from PIL import Image

from biped import NAMES
from native import PARTS, check, read_glb, sha, write_pack
from retarget import prepare


def reference(path):
    """Build clean 53/23-joint descriptors from a local translation-only HD rig."""
    check(path.stat().st_size <= 32*1024*1024, "expected a Classic HD GLB up to 32 MiB")
    doc, _, _, bind = read_glb(path)
    names = NAMES + [f"SKEL_{side}_Finger{finger}{segment}" for side in "LR"
                     for finger in range(5) for segment in range(int(finger > 0), 3+int(finger > 0))]
    check(bind.shape == (53,4,4) and np.isfinite(bind).all(), "need 53 finite Classic bind matrices")
    check([n["name"] for n in doc["nodes"][:53]] == names, "wrong Classic HD joint order")
    rest = np.tile(np.eye(4), (53,1,1))
    rest[:,3,:3] = bind[:,3,:3]
    check(np.allclose(bind, rest, atol=1e-6), "expected translation-only inverse bind matrices")
    parent = [-1]*53
    for i, node in enumerate(doc["nodes"][:53]):
        for j in node.get("children", []):
            check(i < j < 53 and parent[j] == -1, "invalid Classic joint tree")
            parent[j] = i
    check(min(parent[1:]) >= 0, "disconnected Classic rig")
    heads = -bind[:,3,:3].astype(float)

    def descriptor(n):
        nodes = []
        for j in range(n):
            p = parent[j]
            if p >= 0:
                nodes[p].setdefault("children", []).append(j)
            nodes.append(dict(name=names[j], translation=(heads[j] - (heads[p] if p >= 0 else 0)).tolist()))
        nodes.append(dict(name="Avatar", mesh=0, skin=0))
        material = dict(name="Tifa", pbrMetallicRoughness=dict(baseColorTexture=dict(index=0), metallicFactor=0))
        return dict(nodes=nodes, scene=0, scenes=[dict(nodes=[0,n])],
                    skins=[dict(joints=list(range(n)), skeleton=0, inverseBindMatrices=6)],
                    materials=[material], textures=[dict(source=0)], images=[dict(uri="Tifa.png")]), bind[:n]
    hd, reduced = descriptor(53), descriptor(23)
    return hd, reduced, reduced


def save_tex(path, image):
    with path.open("xb") as stream:
        stream.write(struct.pack("<II", *image.size))
        stream.write(image.tobytes())


class ClassicExport:
    def __init__(self, rigs, options):
        self.rigs = rigs
        self.options = options
        self.objects, self.sources, self.tiles, self.lods = [], [], [], []
        self.order = {}

    def rig(self, level):
        return self.rigs[level]

    def write_maps(self, mats, albedo, dest, offsets, step, spans):
        save_tex(dest/PARTS[3], albedo)
        self.tiles = [dict(material=m["name"], xy=list(map(int, xy)), size=step-8,
                           repeat=span.tolist(), defaults=[])
                      for m, xy, span in zip(mats, offsets, spans)]
        for field, filename, default in (("normals", PARTS[4], (128,128,255,255)),
                                         ("specular", PARTS[5], (25,127,29,255))):
            files = self.options.get(field, {})
            check(isinstance(files, dict) and set(files) <= {m["name"] for m in mats},
                  f"{field}: use exact material names from the selected objects")
            page = Image.new("RGBA", (2048,2048), default)
            side = step//2-4
            for entry in self.tiles:
                name = entry["material"]
                if name not in files:
                    entry["defaults"].append(field)
                    continue
                path = Path(files[name])
                check(path.is_absolute() and path.is_file(), f"{field}: need absolute file for {name}")
                with Image.open(path) as source:
                    tile = source.convert("RGBA")
                # Interpolate each packed data channel independently, including alpha.
                rx, ry = entry["repeat"]
                tile = Image.merge("RGBA", [c.resize((side//rx,side//ry), Image.Resampling.BILINEAR)
                                            for c in tile.split()])
                data = np.tile(np.asarray(tile), (ry,rx,1))
                if data.shape[:2] != (side,side):
                    data = np.asarray(Image.fromarray(data).resize((side,side), Image.Resampling.NEAREST))
                padded = np.pad(data, ((2,2),(2,2),(0,0)), mode="edge")
                page.paste(Image.fromarray(padded), tuple(coord//2-2 for coord in entry["xy"]))
            save_tex(dest/filename, page)

    def part(self, name, vertex, loop, material):
        rows = np.column_stack([np.full(len(vertex), len(self.objects)), vertex, loop, material])
        self.sources.append(rows.astype("<u4"))
        self.objects.append(name)

    @staticmethod
    def check_pages(uv, faces):
        pages = np.where(uv[:,1] >= .5, 2, (uv[:,0] >= .5).astype(int))[faces]
        check(np.all(pages == pages[:,0:1]), "triangle crosses Classic atlas pages")

    def level(self, level, used, counts, path):
        self.order[f"lod{level}"] = used
        self.lods.append(dict(file=path.name, sha256=sha(path), **counts))


def export(rigs, work, opts, meshopt):
    dest = work.parent/"Models"
    dest.mkdir()
    data = ClassicExport(rigs, opts)
    mapping = prepare(None, work, dest, opts, meshopt, classic=data)
    source = np.concatenate(data.sources)
    with (work/"surface-map.npz").open("xb") as stream:
        np.savez_compressed(stream, **{k:source[v] for k,v in data.order.items()})
    pack = dest/"Classic290.pack"
    lengths = write_pack(dest, pack)
    return dict(assets_only=True, mapping=mapping, objects=data.objects, tiles=data.tiles,
                surface_columns=["object", "evaluated_vertex", "evaluated_loop", "material"],
                assets=dict(parts=PARTS, lengths=lengths, lods=data.lods, pack_sha256=sha(pack)),
                notes=["Custom topology. Adapt the reader, mesh limits and per-vertex data before use.",
                       "Skin only. No face, strand, view mask, wardrobe, plugin or game runtime included."])
