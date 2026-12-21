"""Offline 313/2138219 asset writer and verifier. No game or installer access."""
import hashlib
import json
import shutil
import struct
from pathlib import Path

import numpy as np

GEOS = [f"Tifa00_{i}.glb" for i in range(3)]
PARTS = GEOS + ["Tifa.tex", "TifaN.tex", "TifaS.tex"]
PINS = [
    "dd47957b5e97dbb70411830c91f0a5a155d5fb6c4952dc3f0555ddf0f789bbfa",
    "36e29c7e6439c7c3582a6c17d67973acc4b26d2c75cb0c30d218a7e3fd976cce",
    "a97e86783293cbbebf15b6164671498b62bc2ad5d44385875aad5bf451cee1b6",
]
TYPES = {5126: "<f4", 5121: "u1", 5123: "<u2", 5125: "<u4"}
KEYS = ("POSITION", "NORMAL", "TEXCOORD_0", "JOINTS_0", "WEIGHTS_0")
DIMS = {"VEC3": 3, "VEC2": 2, "VEC4": 4, "SCALAR": 1, "MAT4": 16}


def check(condition, why):
    if not condition:
        raise ValueError(why)


def sha(file):
    with file.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def read_glb(file):
    b = file.read_bytes()
    magic, version, size, n, tag = struct.unpack_from("<4sIII4s", b)
    check((magic, version, size, tag) == (b"glTF", 2, len(b), b"JSON"), f"GLB header: {file}")
    d = json.loads(b[20:20+n])
    length, tag = struct.unpack_from("<I4s", b, 20+n)
    check(tag == b"BIN\0" and len(b) == 28+n+length and d["buffers"] == [{"byteLength": length}],
          "expected one embedded buffer")
    binary = memoryview(b)[28+n:]

    def get(k, kind, allowed):
        check(isinstance(k, int) and k >= 0, "accessor id")
        a = d["accessors"][k]
        check(a["type"] == kind and a["componentType"] in allowed and not a.get("normalized")
              and "sparse" not in a and a["bufferView"] >= 0, f"accessor layout {k}")
        v = d["bufferViews"][a["bufferView"]]
        dtype = np.dtype(TYPES[a["componentType"]])
        n, dim = a["count"], DIMS[kind]
        off, start = a.get("byteOffset", 0), v.get("byteOffset", 0)
        check(v["buffer"] == 0 and "byteStride" not in v and n > 0 and min(off, start) >= 0
              and off + n*dim*dtype.itemsize <= v["byteLength"] <= length-start, f"buffer bounds {k}")
        return np.frombuffer(binary, dtype, n*dim, start+off).reshape(n, dim)

    (mesh,) = d["meshes"]
    (p,) = mesh["primitives"]
    (s,) = d["skins"]
    check(p.get("mode", 4) == 4 and s["joints"] == list(range(len(s["joints"]))), "triangles/skin order")
    check(d["materials"][p["material"]]["name"] == "Tifa" and d["images"] == [{"uri": "Tifa.png"}],
          "313 material or atlas slot changed")
    attrs = [get(p["attributes"][k], kind, allowed) for k, kind, allowed in zip(
        KEYS, ("VEC3", "VEC3", "VEC2", "VEC4", "VEC4"), ([5126], [5126], [5126], [5121], [5126]))]
    faces = get(p["indices"], "SCALAR", [5123, 5125]).reshape(-1, 3)
    ibm = get(s["inverseBindMatrices"], "MAT4", [5126]).reshape(-1, 4, 4)
    return d, attrs, faces, ibm


def template(root, level):
    file = root / "Files/Models" / GEOS[level]
    check(sha(file) == PINS[level], f"need the unmodified V31.3.1 skeleton template: {file}")
    d, _, _, ibm = read_glb(file)
    return d, ibm


def validate(attrs, faces, joints):
    p, normals, uv, j, w = attrs
    check(1500 <= len(p) <= 90000 and all(len(x) == len(p) for x in attrs), "vertex budget/length")
    check(0 < len(faces) <= 120000 and faces.min() >= 0 and faces.max() < len(p), "triangle budget/index")
    check(all(np.isfinite(x).all() for x in attrs), "non-finite vertex data")
    check(abs(p).max() <= 2 and np.linalg.norm(normals, axis=1).min() > 1e-5, "bounds or zero normal")
    check(uv.min() >= 0 and uv.max() <= 1, "UV outside [0,1]; bake tiling before export")
    check(j.min() >= 0 and j.max() < joints and w.min() >= 0 and w.max() <= 1
          and abs(w.sum(1)-1).max() <= .002, "joint index or normalized weights")
    # lucia_fit.rs: role_joints / triangle_role for the two active components at 2138219.
    bits = np.where(w > 0, np.left_shift(np.uint64(1), j.astype("uint64")), np.uint64(0))
    masks = np.bitwise_or.reduce(np.bitwise_or.reduce(bits, axis=1)[faces], axis=1)
    lower = np.uint64(sum(1 << x for x in [0, 1, 2, 11, 12, 13, 14, 19, 20, 21, 22]))
    legs = np.uint64(sum(1 << x for x in [12, 13, 14, 20, 21, 22]))
    bad = np.flatnonzero(((masks & ~lower) != 0) & ((masks & legs) != 0))
    check(not bad.size, f"incompatible torso/calf weights on {bad.size} triangles, first IDs {bad[:6].tolist()}")
    body = (masks & ~lower) == 0
    counts = [int(body.sum()), int((~body).sum())]
    check(min(counts) > 0, "need both Lucia draw components")
    return dict(vertices=len(p), triangles=len(faces), joints=joints, role2_role3=counts,
                bounds=[p.min(0).tolist(), p.max(0).tolist()])


def write_glb(path, data, faces, ref, ibm):
    counts = validate(data, faces, len(ibm))
    binary, views, acc = bytearray(), [], []

    def add(x, kind, fmt):
        x = np.ascontiguousarray(x, dtype=TYPES[fmt])
        binary.extend(b"\0" * (-len(binary) % 4))
        views.append(dict(buffer=0, byteOffset=len(binary), byteLength=x.nbytes))
        binary.extend(x.tobytes())
        row = dict(bufferView=len(acc), type=kind, componentType=fmt, count=len(x))
        if not acc:
            row.update(min=x.min(0).tolist(), max=x.max(0).tolist())
        acc.append(row)
        return len(acc)-1

    attr = {k: add(a, t, c) for k, a, t, c in zip(KEYS, data, ("VEC3","VEC3","VEC2","VEC4","VEC4"),
                                                 (5126,5126,5126,5121,5126))}
    prim = dict(attributes=attr, indices=add(faces.ravel(), "SCALAR", 5125), material=0)
    check(add(ibm, "MAT4", 5126) == ref["skins"][0]["inverseBindMatrices"], "inverse bind id")
    # Copy only the reference rig, scene wiring and material contract. Never copy mesh/morph bytes.
    doc = {k: ref[k] for k in ("nodes","skins","scene","scenes","materials","textures","images")}
    doc.update(asset={"version": "2.0"}, meshes=[dict(primitives=[prim])], bufferViews=views,
               accessors=acc, buffers=[dict(byteLength=len(binary))])
    meta = json.dumps(doc, separators=(",", ":")).encode()
    meta += b" " * (-len(meta) % 4)
    with path.open("xb") as f:
        f.write(struct.pack("<4sIII4s", b"glTF", 2, 28+len(meta)+len(binary), len(meta), b"JSON"))
        f.write(meta)
        f.write(struct.pack("<I4s", len(binary), b"BIN\0"))
        f.write(binary)
    return counts


def write_pack(folder, out):
    files = [folder/name for name in PARTS]
    lengths = [p.stat().st_size for p in files]
    with out.open("xb") as dest:
        dest.write(struct.pack("<8s6I", b"CLASS290", *lengths))
        for p in files:
            with p.open("rb") as src:
                shutil.copyfileobj(src, dest, 1024**2)
    return lengths


def audit(root, folder, out=None):
    """If out is supplied, create a new pack. Otherwise verify the on-disk pack."""
    lods = []
    for i, name in enumerate(GEOS):
        ref, bind = template(root, i)
        d, attrs, faces, ibm = read_glb(folder/name)
        check(d["nodes"] == ref["nodes"] and d["skins"] == ref["skins"] and np.array_equal(bind, ibm),
              f"wrong rest rig in {name}")
        same = sha(folder/name) == PINS[i]
        check(same or not d["meshes"][0]["primitives"][0].get("targets"), "rebuild and audit custom morphs separately")
        lods.append(dict(original=same, **validate(attrs, faces, len(bind))))
    check((folder/"trial.txt").read_text().split() == ["1", "1", "2138219"], "wrong trial profile")
    for filename, side in zip(PARTS[3:], [4096,2048,2048]):
        f = folder/filename
        with f.open("rb") as src:
            check(src.read(8) == struct.pack("<II", side, side) and f.stat().st_size == 8+4*side**2, filename)
    files = [folder/name for name in PARTS]
    lengths = [p.stat().st_size for p in files]
    h = struct.pack("<8s6I", b"CLASS290", *lengths)
    pack = out if out is not None else folder/"Classic290.pack"
    if out is not None:
        write_pack(folder, pack)
    with pack.open("rb") as src:
        check(src.read(32) == h, "pack header/lengths")
        for p in files:
            with p.open("rb") as f:
                while chunk := f.read(1024**2):
                    check(src.read(len(chunk)) == chunk, f"pack payload differs: {p.name}")
        check(not src.read(1), "trailing data")
    return dict(lods=lods, lengths=lengths, pack_sha256=sha(pack))


def stage(root, dest, lengths):
    """Prepare an isolated guest source copy. Never touch the release or installed paths."""
    origin = root/"Source/Wardrobe"
    src = Path("viper-main/crates/viper/src/native_mesh.rs")
    reader = Path("viper-main/crates/viper-rt/src/classic_reader.rs")
    for rel, pin in [
        (src, "8e868f7e8f634a1b2564c1b03bd847c1cb62aa6ecfaf1acf02616df903363f8f"),
        (reader, "9fcc38512507ddc4c9ad758e37326e3edd796936d6ab5277b558d0d3e39364a3"),
        (src.with_name("lucia_fit.rs"), "1e8477156712e83bfe536714f5b1ebe16e40b163c48181f86d3b89f0f2b3522b")]:
        check(sha(origin/rel) == pin, f"source version drift: {rel}; review before porting")
    check(not dest.resolve().is_relative_to(origin.resolve()), "cannot nest work in template")
    shutil.copytree(origin, dest, ignore=shutil.ignore_patterns(".git","target","*.dll","*.exe"))
    r = (dest/reader).read_text("utf8")
    first, rest = r.split("\n", 1)
    check(first.startswith("const LENGTHS:"), "reader source changed")
    (dest/reader).write_text("const LENGTHS:[usize;6]=["+",".join(map(str,lengths))+"];\n"+rest, "utf8")
    code = (dest/src).read_text("utf8")
    # Keep private drawing and ownership checks intact. The old bins index a different topology.
    for start, end in [
        ("            if select_elbow302(requested,", "            if profile & 4"),
        ("                if expanded && lucia_drw::duo(profile){\n                    patch.flow=",
         "                if !sgs_all.contains(&b.sg())")]:
        check(code.count(start) == 1, f"cannot isolate old deformation block: {start}")
        a = code.index(start)
        b = code.index(end, a)
        code = code[:a] + "            // New avatar: use skinning only until custom deformation tables are ready.\n" + code[b:]
    (dest/src).write_text(code, "utf8")

