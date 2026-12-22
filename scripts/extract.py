"""Run in an isolated Blender 4.5 LTS / 5.x process, never in an open user scene."""
import json
import sys
from pathlib import Path

import bpy
import numpy as np

# The standalone bpy interpreter uses -I. Import only the shared IO helper, not the UI.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "blender/gta6_avatar_studio"))
try:
    from model_io import import_model, material_tree
finally:
    sys.path.pop(0)

bpy.context.preferences.filepaths.use_scripts_auto_execute = False
source, out, mode, opts = sys.argv[sys.argv.index("--")+1:]
source, out = Path(source), Path(out)
opts = json.loads(Path(opts).read_text("utf-8-sig"))
ext = source.suffix.lower()
if ext == ".blend":
    importer = "wm.open_mainfile"
    if "FINISHED" not in bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=False, use_scripts=False):
        raise RuntimeError(f"Blender {bpy.app.version_string}: could not open {source.name}")
else:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    importer = import_model(source)

scene = bpy.context.scene
rigs = [r for r in scene.objects if r.type == "ARMATURE"]
meshes = [o for o in scene.objects if o.type == "MESH"]
report = dict(blender=bpy.app.version_string, importer=importer,
              rigs={r.name: [b.name for b in r.data.bones] for r in rigs}, objects=[],
              images=[dict(name=i.name, packed=bool(i.packed_file), file=Path(i.filepath).name)
                      for i in bpy.data.images if i.source == "FILE"])


def dump(name, obj):
    (out/name).write_text(json.dumps(obj, ensure_ascii=False, indent=2), "utf8")


for obj in meshes:
    m = obj.data
    rig = obj.find_armature()
    report["objects"].append(dict(name=obj.name, visible=obj.visible_get(), render=not obj.hide_render,
        rig=rig.name if rig else None, vertices=len(m.vertices), triangles=sum(len(f.vertices)-2 for f in m.polygons),
        uv=[u.name for u in m.uv_layers], modifiers=[m.type for m in obj.modifiers],
        materials=[s.name for s in obj.material_slots], morphs=list(m.shape_keys.key_blocks.keys()) if m.shape_keys else []))
dump("inventory.json", report)


def xyz(p):
    return [p.x, p.z, -p.y]


def texture(mat, index):
    # Only the simplest common material is unambiguous. Never follow an arbitrary node chain.
    if not mat:
        return dict(name="(unassigned)", issue="missing material")
    record = dict(name=mat.name)
    if opts.get("textures", {}).get(mat.name):
        record["override"] = opts["textures"][mat.name]
        return record
    tree = material_tree(mat)
    if tree is None:
        record["color"] = list(mat.diffuse_color)
        return record
    node = next((n for n in tree.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None)
    shader = node.inputs["Surface"].links[0].from_node if node and node.inputs["Surface"].links else None
    if not shader or shader.type != "BSDF_PRINCIPLED":
        return dict(**record, issue="bake custom shader or supply a texture")
    base = shader.inputs["Base Color"]
    alpha = shader.inputs["Alpha"]
    if not base.links:
        if alpha.links:
            return dict(**record, issue="bake separate opacity")
        return dict(**record, color=list(base.default_value)[:3]+[alpha.default_value])
    tex = base.links[0].from_node
    if tex.type != "TEX_IMAGE" or not tex.image or tex.inputs["Vector"].links:
        return dict(**record, issue="bake mapped or layered color")
    if alpha.links and alpha.links[0].from_node != tex:
        return dict(**record, issue="bake separate opacity")
    img = tex.image
    record["alpha"] = bool(alpha.links)
    if img.packed_file:
        record["packed"] = f"base-{index}.img"
        (out/record["packed"]).write_bytes(img.packed_file.data)
    else:
        p = Path(bpy.path.abspath(img.filepath, library=img.library)).resolve()
        if not p.is_relative_to(source.parent) or not p.is_file():
            return dict(**record, issue=f"missing/outside source directory: {img.name}")
        record["external"] = str(p)
    return record


def extract():
    pick = opts.get("objects")
    chosen = [o for o in meshes if (o.name in pick if pick is not None else
              o.visible_get() and not o.hide_render and len(o.data.polygons) > 0)]
    if not chosen or (pick is not None and {o.name for o in chosen} != set(pick)):
        raise ValueError("check objects against inventory.json")
    rigid = opts.get("rigid", {})
    dynamic = [o for o in chosen if o.name not in rigid]
    rig = dynamic[0].find_armature() if dynamic else None
    if set(rigid) - {o.name for o in chosen}:
        raise ValueError("rigid object must be among selected objects")
    if not rig or any(o.find_armature() != rig for o in dynamic):
        raise ValueError("select meshes sharing one armature; skin rigid accessories before export")
    rig.data.pose_position = "REST"
    bpy.context.view_layer.update()
    bones = list(rig.data.bones)
    ids = {b.name:i for i,b in enumerate(bones)}
    manifest = dict(rig=rig.name, bones=[dict(name=b.name, parent=ids[b.parent.name] if b.parent else -1,
        head=xyz(rig.matrix_world @ b.head_local)) for b in bones], objects=[], materials=[])
    materials = {}
    deps = bpy.context.evaluated_depsgraph_get()
    for obj in chosen:
        evaluated = obj.evaluated_get(deps)
        m = evaluated.to_mesh(preserve_all_data_layers=True, depsgraph=deps)
        try:
            if not len(m.polygons):
                manifest.setdefault("empty_after_modifiers", []).append(obj.name)
                continue
            if not m.uv_layers.active:
                raise ValueError(f"{obj.name}: unwrap UV first")
            M = evaluated.matrix_world
            N = M.to_3x3().inverted().transposed()
            p = np.asarray([xyz(M @ v.co) for v in m.vertices], "<f4")
            groups = [ids.get(g.name, -1) for g in obj.vertex_groups]
            influences = [(v.index, groups[g.group], g.weight) for v in m.vertices for g in v.groups
                          if g.group < len(groups) and groups[g.group] >= 0 and g.weight > 0]
            if obj.name in rigid:
                influences = [(v.index,ids[rigid[obj.name]],1.0) for v in m.vertices]
            if not influences:
                raise ValueError(f"{obj.name}: no bone weights")
            m.calc_loop_triangles()
            loops = np.asarray([tuple(t.loops) for t in m.loop_triangles], "<i4").reshape(-1, 3)
            if not len(loops):
                continue
            if M.to_3x3().determinant() < 0:
                loops = loops[:, [0,2,1]]
            mats = np.asarray([t.material_index for t in m.loop_triangles], "<i4")
            global_ids = {}
            for k in np.unique(mats):
                mat = evaluated.material_slots[int(k)].material if k < len(evaluated.material_slots) else None
                if mat not in materials:
                    materials[mat] = len(materials)
                    manifest["materials"].append(texture(mat, materials[mat]))
                global_ids[k] = materials[mat]
            fn = f"part-{len(manifest['objects'])}.npz"
            manifest["objects"].append(dict(file=fn, name=obj.name))
            uv = np.empty((len(m.loops), 2), dtype="<f4")
            m.uv_layers.active.uv.foreach_get("vector", uv.ravel())
            uv[:, 1] = 1.0 - uv[:, 1]
            np.savez(out/fn, p=p, influences=np.asarray(influences,"<f4"),
                     vi=np.asarray([l.vertex_index for l in m.loops],"<i4"),
                     n=np.asarray([xyz((N @ c.vector).normalized()) for c in m.corner_normals],"<f4"),
                     uv=uv,
                     loops=loops, mat=np.asarray([global_ids[k] for k in mats],"<i4"))
        finally:
            evaluated.to_mesh_clear()
    if not manifest["objects"]:
        raise ValueError("no surfaces after modifiers")
    dump("scene.json", manifest)


if mode == "prepare":
    extract()
print("AVATAR_EXTRACT_OK")
