"""Blender -> one compact, skinned GLB + RGBA8 atlas for the generic VIper template."""
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess

import numpy as np
from native import check
from retarget import atlas, aliases, norm, unit, four

HERE = Path(__file__).resolve().parent
NAMES = ["Hips","Spine1","Spine2","Spine3","Spine4","Neck","Head"] + [
    side + part for side in ("Left","Right") for part in
    ("Clavicle","UpperArm","Forearm","Hand","Thigh","Calf","Foot","Toe")]
PARENTS = [-1,0,1,2,3,4,5,4,7,8,9,0,11,12,13,4,15,16,17,0,19,20,21]


def rig(bones, cfg):
    lookup = aliases(NAMES)
    override, fold = cfg.get("bones", {}), cfg.get("fold", {})
    check(not (set(override) & set(fold)), "a bone cannot be both anchor and fold")
    check((set(override)|set(fold)) <= {b["name"] for b in bones}, "unknown source bone in settings")
    check(len(set(override.values())) == len(override), "use fold for repeated targets")
    direct, anchors, rank = {}, {}, {}
    for i, b in enumerate(bones):
        name = b["name"]
        if name in fold:
            continue
        key = norm(name).removeprefix("skel")
        k = lookup.get(key)
        if "mixamorig" in name.lower() and key in ("spine1","spine2"):
            k = {"spine1":2,"spine2":4}[key]
        if name in override:
            k = NAMES.index(override[name])
        if k is None or k >= 23:
            continue
        direct[i] = k
        priority = 8*int(name in override) + 2*int(name.startswith("DEF-")) + int(name == NAMES[k])
        if priority > rank.get(k, -1):
            rank[k], anchors[k] = priority, i
    missing = [NAMES[i] for i in (0,5,6,8,9,10,11,12,13,16,17,18,19,20,21) if i not in anchors]
    check(not missing, f"map source bones in settings.bones: {missing}")
    for i,b in enumerate(bones):
        if b["name"] in fold:
            k = NAMES.index(fold[b["name"]])
            check(k in anchors, "fold destination must have an anchor")
            direct[i] = k
    used = sorted(anchors)
    remap = {k:i for i,k in enumerate(used)}
    mapping = []
    for i in range(len(bones)):
        while i >= 0 and i not in direct:
            i = bones[i]["parent"]
        mapping.append(-1 if i < 0 else remap[direct[i]])
    heads = np.array([bones[anchors[k]]["head"] for k in used],dtype="<f4")
    check(np.isfinite(heads).all(), "non-finite joint coordinates")
    nodes = []
    for i,k in enumerate(used):
        parent = PARENTS[k]
        while parent >= 0 and parent not in remap:
            parent = PARENTS[parent]
        offset = heads[i].copy()
        if parent >= 0:
            offset -= heads[remap[parent]]
            nodes[remap[parent]].setdefault("children",[]).append(i)
        nodes.append(dict(name=NAMES[k],translation=offset.tolist()))
    return nodes, heads, np.asarray(mapping), {NAMES[k]:bones[anchors[k]]["name"] for k in used}


def encode(nodes, heads, arrays, faces):
    buf, views, accessors = bytearray(), [], []
    def add(value, dtype, component, kind):
        data = np.ascontiguousarray(value,dtype=dtype)
        buf.extend(bytes(-len(buf)%4))
        views.append(dict(buffer=0,byteOffset=len(buf),byteLength=data.nbytes))
        buf.extend(data.tobytes())
        rec = dict(bufferView=len(views)-1,componentType=component,type=kind,count=len(data))
        if not accessors:
            rec.update(min=data.min(axis=0).tolist(),max=data.max(axis=0).tolist())
        accessors.append(rec)
        return len(accessors)-1
    pos, normals, uv, ids, weights = arrays
    attrs = dict(POSITION=add(pos,"<f4",5126,"VEC3"),NORMAL=add(normals,"<f4",5126,"VEC3"),
                 TEXCOORD_0=add(uv,"<f4",5126,"VEC2"),JOINTS_0=add(ids,"u1",5121,"VEC4"),
                 WEIGHTS_0=add(weights,"<f4",5126,"VEC4"))
    indices = add(faces.ravel(),"<u4",5125,"SCALAR")
    rest = np.tile(np.eye(4,dtype="<f4"),(len(nodes),1,1))
    rest[:,3,:3] = -heads
    skin = dict(joints=list(range(len(nodes))),skeleton=0,inverseBindMatrices=add(rest,"<f4",5126,"MAT4"))
    doc = dict(asset={"version":"2.0"}, scene=0, scenes=[dict(nodes=[0,len(nodes)])],
               nodes=nodes+[dict(mesh=0,skin=0)], skins=[skin], buffers=[dict(byteLength=len(buf))],
               materials=[dict(name="Avatar")],bufferViews=views,accessors=accessors,
               meshes=[dict(primitives=[dict(attributes=attrs,indices=indices,material=0)])])
    meta = json.dumps(doc,separators=(",",":")).encode()
    meta += b" " * (-len(meta)%4)
    return (struct.pack("<4sIII4s",b"glTF",2,28+len(meta)+len(buf),len(meta),b"JSON") +
            meta + struct.pack("<I4s",len(buf),b"BIN\0") + buf)


def reduce_faces(arrays, faces, args, work):
    p, n, uv, j, w = arrays
    check(1 <= args.faces <= 120000, "faces must be between 1 and 120000")
    if len(faces) > args.faces:
        check(shutil.which("node") and args.meshopt.is_file(), "install meshoptimizer 0.25.0 and Node for reduction")
        path = work/"lod.bin"
        with path.open("xb") as stream:
            stream.write(struct.pack("<II",len(p),len(faces)))
            p.astype("<f4").tofile(stream)
            np.column_stack([n,uv,w[:,:3]]).astype("<f4").tofile(stream)
            faces.astype("<u4").tofile(stream)
        subprocess.run(["node",str(HERE/"simplify.cjs"),str(args.meshopt.resolve()),str(path),
                        str(work/"indices-"),str(args.faces)],check=True)
        faces = np.fromfile(work/"indices-0",dtype="<u4").reshape(-1,3)
    check(len(faces) and faces.max() < len(p), "no valid triangles")
    used, idx = np.unique(faces,return_inverse=True)
    check(len(used) <= 65535, "reduce geometry for the compact route")
    return [x[used] for x in arrays], idx.reshape(-1,3)


def convert(args,work):
    source = args.model.resolve(strict=True)
    cfg = json.loads(args.settings.read_text("utf-8-sig")) if args.settings else {}
    check(isinstance(cfg,dict) and set(cfg) <= {"objects","bones","fold","rigid","textures","repeat","triangles"},
          "unknown settings")
    work.mkdir()
    settings = work/"settings.json"
    settings.write_text(json.dumps(cfg),"utf8")
    command = [str(args.blender.resolve(strict=True)),"-b","-t","1","--factory-startup","--disable-autoexec",
               "--python-exit-code","1","--python",str(HERE/"extract.py"),"--",str(source),str(work),"prepare",str(settings)]
    env = {k:v for k,v in os.environ.items() if k not in ("PYTHONPATH","BLENDER_USER_SCRIPTS")}
    with (work/"blender.log").open("xb") as log:
        proc = subprocess.run(command,cwd=work,env=env,stdout=log,stderr=subprocess.STDOUT)
    check(proc.returncode == 0 and (work/"scene.json").is_file(), f"see {work/'blender.log'}")
    scene = json.loads((work/"scene.json").read_text("utf8"))
    bones = scene["bones"]
    nodes, heads, mapping, anchors = rig(bones,cfg)
    offsets, size, low, span = atlas(scene["materials"],work,work,scene["objects"],cfg.get("repeat",[]),compact=True)
    data, faces, count = [], [], 0
    for obj in scene["objects"]:
        with np.load(work/obj["file"],allow_pickle=False) as part:
            p, vi, n, uv, loops, mat = (part[k] for k in ("p","vi","n","uv","loops","mat"))
            v, bone, weight = part["influences"].T
        joints = mapping[bone.astype(int)]
        check(np.min(joints) >= 0, f"{obj['name']}: use fold for unassigned bones")
        w = np.zeros((len(p),len(nodes)),dtype="<f4")
        np.add.at(w,(v.astype(int),joints),weight)
        ids, weights = four(w)
        corner, tile = loops.ravel(), np.repeat(mat,3)
        orig = vi[corner]
        normal = unit(n[corner])
        coords = (uv[corner]-low[tile])/span[tile]
        check(np.isfinite(coords).all() and coords.min() >= -1e-5 and coords.max() <= 1.00001,
              "bake or declare repeating UVs")
        coords = (np.clip(coords,0,1)*size+offsets[tile])/4096
        _,keep,idx = np.unique(np.column_stack([orig,normal,coords]),axis=0,return_index=True,return_inverse=True)
        sel = orig[keep]
        data.append((p[sel],normal[keep],coords[keep],ids[sel],weights[sel]))
        faces.append(idx.reshape(-1,3)+count)
        count += len(sel)
    arrays = [np.concatenate(x) for x in zip(*data)]
    check(all(np.isfinite(x).all() for x in arrays), "non-finite mesh data")
    arrays, faces = reduce_faces(arrays,np.concatenate(faces),args,work)
    summary = dict(target=args.target,anchors=anchors,vertices=len(arrays[0]),triangles=len(faces),
                   bounds=[arrays[0].min(0).tolist(),arrays[0].max(0).tolist()],rest="source",texture="UV0")
    (work/"mapping.json").write_text(json.dumps(summary,indent=2,ensure_ascii=False),"utf8")
    return encode(nodes,heads,arrays,faces), (work/"albedo.tex").read_bytes()
