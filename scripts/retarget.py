"""Rest-space approximation for biped previews. Surface issues explicitly instead of filling with old data."""
import json
import math
import re
import struct
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image
from native import GEOS, PARTS, check, template, write_glb


def norm(s):
    s = s.rsplit(":", 1)[-1].lower()
    s = re.sub(r"^(?:def-|mixamorig\d*|j_bip_|bip0*1[ _])", "", s)
    return re.sub("[^a-z0-9]", "", s)


def aliases(names):
    table = {norm(name): i for i, name in enumerate(names)}
    table.update(hip=0, pelvis=0, chips=0, spine=1, cspine=1, chest=3, cchest=3,
                 upperchest=4, cupperchest=4, neck01=5, cneck=5, chead=6)
    for i in range(1, 5):
        table[f"spine0{i}"] = i
    for side, offset, fingers in [("left",7,23), ("right",15,38)]:
        for k, tokens in enumerate(["shoulder clavicle", "arm upperarm", "forearm lowerarm",
                                     "hand wrist", "upleg upperleg thigh", "leg lowerleg shin calf",
                                     "foot ankle", "toe toes toebase"]):
            for token in tokens.split():
                for variant in [side+token, token+side[0], side[0]+token]:
                    table[variant] = offset+k
        for k, finger in enumerate(["thumb","index","middle","ring","pinky"]):
            for seg in range(1, 4):
                for f in [finger, "little" if k == 4 else finger]:
                    for token in [f"{side}hand{f}{seg}", f"{f}0{seg}{side[0]}", f"{side[0]}{f}{seg}"]:
                        table[token] = fingers+3*k+seg-1
    return table


def unit(v):
    l = np.linalg.norm(v, axis=-1, keepdims=True)
    check(np.isfinite(l).all() and np.min(l) > 1e-7, "degenerate bone axis or normal")
    return v/l


def frame(heads):
    up = unit(heads[5]-heads[0])
    front = unit(np.cross(heads[8]-heads[16], up))
    return np.stack([np.cross(up, front), up, front])


def rig_map(bones, names, target, overrides, folds=None):
    table = aliases(names)
    direct, anchors, rank = {}, {}, {}
    source = np.asarray([b["head"] for b in bones])
    explicit = set(overrides)
    check(not (explicit - {b["name"] for b in bones}), "unknown source bone in settings")
    for i,bone in enumerate(bones):
        name = bone["name"]
        key = norm(name)
        k = table.get(key)
        if "mixamorig" in name.lower() and key in ("spine1", "spine2"):
            k = {"spine1":2, "spine2":4}[key]
        if name in overrides:
            k = names.index(overrides[name])
        if k is None:
            continue
        direct[i] = k
        score = (4 if name in explicit else 0) + (2 if name.startswith("DEF-") else 0) + int(name == names[k])
        if score > rank.get(k,-1):
            anchors[k], rank[k] = i, score
    need = [0,5,6,8,9,10,11,12,13,16,17,18,19,20,21]
    missing = [names[k] for k in need if k not in anchors]
    check(not missing, f"map required bones in settings.bones: {missing}")
    heads = {k:source[i] for k,i in anchors.items()}
    orient = frame(heads).T @ frame(target)
    scale = np.linalg.norm(target[5]-target[0])/np.linalg.norm(heads[5]-heads[0])
    # Bone-local prealignment takes A/T-pose arms into account. No joint rotations are copied.
    rotations = np.tile(orient, (53,1,1))
    scales = np.full(53,scale)
    for k, child in [(8,9),(9,10),(11,12),(12,13),(16,17),(17,18),(19,20),(20,21)]:
        a, b = (heads[child]-heads[k]) @ orient, target[child]-target[k]
        x, y = unit(a), unit(b)
        dot = x @ y
        check(dot > -.95, f"reverse limb: {names[k]}")
        skew = np.outer(x,y) - np.outer(y,x)
        rotations[k] = orient @ (np.eye(3)+skew+skew@skew/(1+dot))
        scales[k] = np.linalg.norm(b)/np.linalg.norm(a)
        check(.35 < scales[k]/scale < 2.8, f"check proportions: {names[k]}")
    for k, parent in [(10,9),(18,17)]:
        rotations[k] = rotations[parent]
    rotations[23:38] = rotations[10]
    rotations[38:] = rotations[18]
    origins = np.zeros((53,3))
    for k,i in anchors.items():
        origins[k] = source[i]
    fallback = {i:names.index(folds[b["name"]]) for i,b in enumerate(bones) if folds and b["name"] in folds}
    check(len(fallback) == len(folds or {}), "unknown source bone in fold")
    check(all(k in anchors for k in fallback.values()), "fold requires an existing target anchor")
    check(not set(fallback).intersection(anchors.values()), "fold cannot replace an anchor")
    check(len(set(overrides.values())) == len(overrides), "use fold for extra bones sharing one anchor")
    mapping = np.full(len(bones), -1, dtype=np.int32)
    for i in range(len(bones)):
        j = i
        while j >= 0 and j not in direct and j not in fallback:
            j = bones[j]["parent"]
        if j >= 0:
            mapping[i] = fallback[j] if j in fallback else direct[j]
    info = dict(anchors={names[k]:bones[i]["name"] for k,i in anchors.items()}, scale=float(scale), folded={})
    return mapping, direct, origins, rotations, scales, info


def atlas(mats, work, dest, parts, repeat, compact=False, classic=None):
    low = np.zeros((len(mats),2),int)
    high = np.ones_like(low)
    for obj in parts:
        with np.load(work/obj["file"],allow_pickle=False) as f:
            coords, indices, slots = f["uv"], f["loops"], f["mat"]
        for slot in np.unique(slots):
            tile = coords[indices[slots == slot]]
            low[slot] = np.minimum(low[slot], np.floor(tile.min((0,1))+1e-5).astype(int))
            high[slot] = np.maximum(high[slot], np.ceil(tile.max((0,1))-1e-5).astype(int))
    spans = high-low
    for i,m in enumerate(mats):
        if max(spans[i]) > 1:
            check(m["name"] in repeat and max(spans[i]) <= 4,
                  f"{m['name']}: confirm repeating UV via repeat or bake to [0,1]")
    issues = [m["name"]+": "+m["issue"] for m in mats if "issue" in m]
    check(not issues, "materials need textures or baking: " + " | ".join(issues))
    check(0 < len(mats) <= 64, "first consolidate materials into 1–64 tiles")
    size = 4096
    columns = math.ceil(math.sqrt(len(mats)))
    if classic is not None:
        # Keep every material inside one Classic page, including after LOD reduction.
        columns += columns % 2
    step = size // columns
    if classic is not None:
        step -= step % 2
    image = Image.new("RGBA", (size,size), (0,0,0,255))
    offsets = []
    for i,m in enumerate(mats):
        if "color" in m:
            c = np.clip(np.asarray(m["color"],float), 0, 1)
            c[:3] = np.where(c[:3] <= .0031308, c[:3]*12.92, 1.055*c[:3]**(1/2.4)-.055)
            tile = Image.new("RGBA", (1,1), tuple(np.rint(c*255).astype(int)))
        else:
            file = work/m["packed"] if "packed" in m else Path(m.get("override") or m["external"])
            check(file.is_absolute() and file.is_file(), f"need absolute texture path: {file}")
            with Image.open(file) as src:
                tile = src.convert("RGBA")
            if m.get("alpha") is False:
                tile.putalpha(255)
        x, y = (i % columns)*step, (i//columns)*step
        if classic is not None:
            half = columns // 2
            x, y = [(c//half)*2048 + (c%half)*step for c in (i%columns, i//columns)]
        rx, ry = spans[i]
        if rx > 1 or ry > 1:
            tile = tile.resize(((step-8)//rx,(step-8)//ry),Image.Resampling.LANCZOS)
            tile = Image.fromarray(np.tile(np.asarray(tile),(ry,rx,1)))
        tile = tile.resize((step-8,step-8),Image.Resampling.LANCZOS)
        image.paste(Image.fromarray(np.pad(np.asarray(tile),((4,4),(4,4),(0,0)),mode="edge")), (x,y))
        offsets.append([x+4,y+4])
    if compact:
        small = image.resize((2048,2048),Image.Resampling.LANCZOS)
        (dest/"albedo.tex").write_bytes(struct.pack("<II",2048,2048) + small.tobytes())
        return np.asarray(offsets), step-8, low, spans
    image.save(dest/"Tifa.png", compress_level=1)
    if classic is not None:
        classic.write_maps(mats, image, dest, offsets, step, spans)
        return np.asarray(offsets), step-8, low, spans
    for channel,side,color in zip(PARTS[3:],[4096,2048,2048],[None,(128,128,255,255),(25,127,29,255)]):
        with (dest/channel).open("xb") as f:
            f.write(struct.pack("<II",side,side))
            f.write(image.tobytes() if color is None else bytes(color)*(side*side))
    return np.asarray(offsets), step-8, low, spans


def four(weights):
    indices = np.argsort(-weights,axis=1,kind="stable")[:,:4]
    w = np.take_along_axis(weights,indices,axis=1)
    total = w.sum(1,keepdims=True)
    check(np.min(total) > 1e-6, "unweighted vertices; assign skin weights")
    return indices.astype("u1"), (w/total).astype("<f4")


def prepare(root, work, dest, opts, meshopt, *, classic=None):
    scene = json.loads((work/"scene.json").read_text("utf8"))
    rig = classic.rig if classic is not None else lambda level: template(root, level)
    ref, bind = rig(0)
    target = -bind[:,3,:3].astype(float)
    names = [x["name"] for x in ref["nodes"][:53]]
    bones = scene["bones"]
    mapping, direct, origins, rot, scale, info = rig_map(bones,names,target,opts.get("bones",{}),opts.get("fold",{}))
    offsets, extent, low, spans = atlas(scene["materials"],work,dest,scene["objects"],opts.get("repeat",[]),classic=classic)
    info["empty_after_modifiers"] = scene.get("empty_after_modifiers", [])
    info["rigid"] = opts.get("rigid",{})
    info["tiles"] = [m["name"] for m in scene["materials"]]
    data, count, triangles = [], 0, []
    for obj in scene["objects"]:
        with np.load(work/obj["file"],allow_pickle=False) as f:
            p, vi, n, uv, loops, mat = (f[k] for k in ("p","vi","n","uv","loops","mat"))
            vid, bid, weight = f["influences"].T
        bid = bid.astype(int)
        bad = [bones[k]["name"] for k in np.unique(bid) if mapping[k] < 0]
        check(not bad, f"{obj['name']}: map orphan bones: {bad[:25]}")
        info["folded"].update({bones[k]["name"]:names[mapping[k]] for k in np.unique(bid) if k not in direct})
        weights = np.zeros((len(p),53),dtype="<f4")
        np.add.at(weights, (vid.astype(int),mapping[bid]),weight)
        ids, w = four(weights)
        pos = np.zeros_like(p)
        normals = np.zeros_like(n)
        for k in range(4):
            ids_k = ids[:,k]
            R = rot[ids_k]
            temp = np.einsum("bi,bij->bj",p-origins[ids_k],R)
            pos += (temp*scale[ids_k,None]+target[ids_k])*w[:,k,None]
            normals += np.einsum("bi,bij->bj",n,R[vi])*w[vi,k,None]
        corners = loops.ravel()
        keys = vi[corners]
        tile_id = np.repeat(mat,3)
        uv = (uv[corners]-low[tile_id])/spans[tile_id]
        check(uv.min() >= -1e-5 and uv.max() <= 1.00001, f"{obj['name']}: bake repeating UVs")
        uv = (np.clip(uv,0,1)*extent+offsets[tile_id])/4096
        # Deduplicate by source vertex, split normals and UV coordinates, preserving material seams.
        normals = normals[corners]
        zero = np.linalg.norm(normals,axis=1) < 1e-7
        if zero.any():
            points = pos[keys.reshape(-1,3)[np.flatnonzero(zero)//3]].astype(float)
            face_n = np.cross(points[:,1]-points[:,0],points[:,2]-points[:,0])
            lengths = np.linalg.norm(face_n,axis=1,keepdims=True)
            check(lengths.min() > 1e-14, "remove degenerate faces with missing normals")
            normals[zero] = face_n/lengths
            info.setdefault("rebuilt_corner_normals",{})[obj["name"]] = int(zero.sum())
        normals = unit(normals)
        _, keep, inv = np.unique(np.column_stack([keys, np.round(normals,5), np.round(uv,7)]),
                                 axis=0,return_index=True,return_inverse=True)
        selected = keys[keep]
        if classic is not None:
            classic.part(obj["name"], selected, corners[keep], tile_id[keep])
        data.append((pos[selected],normals[keep],uv[keep],ids[selected],w[selected]))
        triangles.append(inv.reshape(-1,3)+count)
        count += len(keep)
    p,n,uv,j,w = [np.concatenate(chunk) for chunk in zip(*data)]
    faces = np.concatenate(triangles)
    budgets = opts.get("triangles",[96000,13500,7600])
    check(len(budgets)==3 and all(type(x) is int for x in budgets)
          and 120000 >= budgets[0] >= budgets[1] >= budgets[2] > 0, "invalid triangle targets")
    inp = work/"lod.bin"
    with inp.open("xb") as f:
        f.write(struct.pack("<II",len(p),len(faces)))
        p.astype("<f4").tofile(f)
        groups = w[:,:3] if classic is None else np.column_stack([
            (w*np.isin(j, region)).sum(axis=1) for region in
            ((11,12,13,14), (19,20,21,22), (8,9,10,16,17,18))])
        np.column_stack([n,uv,groups]).astype("<f4").tofile(f)
        faces.astype("<u4").tofile(f)
    subprocess.run(["node", str(Path(__file__).with_name("simplify.cjs")),str(meshopt.resolve()),
                    str(inp),str(work/"indices-"),*map(str,budgets)], check=True)
    for level,name in enumerate(GEOS):
        idx = np.fromfile(work/f"indices-{level}",dtype="<u4")
        check(0 < len(idx) and idx.max() < len(p), "bad LOD indices")
        used, idx = np.unique(idx,return_inverse=True)
        ids, weights = j[used], w[used]
        if level:
            small = np.zeros((len(used),23),"<f4")
            joint = np.where(ids<23,ids,np.where(ids<38,10,18))
            np.add.at(small,(np.arange(len(used))[:,None],joint),weights)
            ids,weights = four(small)
        faces = idx.reshape(-1,3)
        data = [p[used],n[used],uv[used],ids,weights]
        if classic is not None:
            classic.check_pages(data[2], faces)
        counts = write_glb(dest/name, data, faces, *rig(level))
        if classic is not None:
            classic.level(level, used, counts, dest/name)
    (dest/"trial.txt").write_bytes(b"1 1 2138219\r\n")
    return info
