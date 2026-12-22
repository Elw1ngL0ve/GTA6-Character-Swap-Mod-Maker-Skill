"""Blender main-thread command implementations. No code evaluation or shell access."""
from contextlib import nullcontext
import math
from pathlib import Path
import bpy
from mathutils import Vector, Euler, Quaternion, Matrix
from . import bl_info
from .model_io import import_model, material_tree
from .motion import MOTIONS, humanoid, samples
from .classic import prepared

_preview = None
status = ""


def versions():
    return {"blender":bpy.app.version_string, "studio":".".join(map(str, bl_info["version"]))}


def need(test, message):
    if not test:
        raise ValueError(message)


def obj(name):
    o = bpy.context.view_layer.objects.get(name) if isinstance(name,str) else None
    need(o is not None, f"当前视图层找不到对象 {name!r}")
    return o


def target(name=None):
    ctx = bpy.context
    if name:
        rig = obj(name)
    else:
        rig = getattr(ctx.window_manager, "ga_target", None)
        if not rig or ctx.view_layer.objects.get(rig.name) != rig:
            rig = ctx.object
            if rig and rig.type != "ARMATURE":
                rig = rig.find_armature()
            if not rig:
                rigs = [o for o in ctx.view_layer.objects if o.type == "ARMATURE"]
                need(len(rigs) == 1, "请先选择一个骨架，或用 --rig 指定名称")
                rig = rigs[0]
    need(rig.type == "ARMATURE", "目标不是骨架")
    return rig


def select(o):
    ctx = bpy.context
    need(ctx.mode == "OBJECT" or ctx.object == o, "切换对象前请先回到物体模式")
    need(o.visible_get() and not o.hide_select, "对象不可见或被锁定")
    if ctx.mode == "OBJECT":
        for item in ctx.selected_objects:
            item.select_set(False)
        o.select_set(True)
        ctx.view_layer.objects.active = o
    if o.type == "ARMATURE":
        ctx.window_manager.ga_target = o


def screen():
    win = bpy.context.window
    return win.screen if win else None


def playing():
    return bool(screen() and screen().is_animation_playing)


def playback(run):
    if run != playing():
        need(screen() is not None, "播放需要 Blender 窗口")
        if run:
            bpy.ops.screen.animation_play()
        else:
            bpy.ops.screen.animation_cancel(restore_frame=False)


def redraw():
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type in {"VIEW_3D","DOPESHEET_EDITOR","GRAPH_EDITOR","PROPERTIES"}:
                area.tag_redraw()


def focus(o, direction="three", bones=None, texture=False):
    sc = screen()
    need(sc and direction in ("front","back","left","right","three","current"), "无可用视图或视角名称错误")
    objects = [o]
    if o.type == "ARMATURE":
        meshes = [m for m in bpy.context.view_layer.objects if m.type == "MESH"
                  and m.visible_get() and m.find_armature() == o]
        objects = meshes or [o]
        if bones is not None:
            need(bones in ("on","off"), "bones = on / off")
            o.show_in_front = bones == "on"
    bpy.context.view_layer.update()
    pts = [m.matrix_world @ Vector(v) for m in objects for v in m.bound_box]
    low, high = [Vector([fn(row) for row in zip(*pts)]) for fn in (min,max)]
    areas = [a for a in sc.areas if a.type == "VIEW_3D"]
    need(areas, "请先打开一个 3D 视口")
    area = max(areas, key=lambda a:a.width*a.height)
    space = area.spaces.active
    region = space.region_3d
    if direction != "current":
        look = {"front":(0,1,0), "back":(0,-1,0), "left":(1,0,0),
                "right":(-1,0,0), "three":(-.47,1,-.14)}[direction]
        region.view_rotation = Vector(look).to_track_quat("-Z","Y")
    region.view_perspective = "PERSP"
    region.view_location = (low+high)*.5
    size = high-low
    aspect = area.width/max(1,area.height)
    region.view_distance = max(.2, .86*(space.lens/50)*max(size.z*max(1.,aspect),
                               max(size.x,size.y)*max(1.,1./aspect)))
    if texture:
        space.shading.type = "SOLID"
        space.shading.light = "STUDIO"
        space.shading.color_type = "TEXTURE"
        space.shading.show_specular_highlight = True
    if bones is not None:
        space.overlay.show_bones = bones == "on"
        space.overlay.show_relationship_lines = False
        space.overlay.show_outline_selected = bones == "on"
    return {"object":o.name,"view":direction}


def load(path, rest_fit=None):
    need(bpy.context.mode == "OBJECT", "导入前请回到物体模式")
    path = Path(path).expanduser()
    ext = path.suffix.lower()
    need(path.is_absolute() and ext in {".glb",".gltf",".fbx"} and path.is_file(),
         "请选择存在的本地 GLB、glTF 或 FBX 文件")
    need(not rest_fit or ext == ".glb", "静置修形需要匹配的 Classic 高清 GLB")
    existing = {o.as_pointer() for o in bpy.data.objects}
    model = prepared(path,rest_fit) if ext == ".glb" else nullcontext((path,False))
    with model as (source,classic):
        importer = import_model(source)
    new = [o for o in bpy.context.view_layer.objects if o.as_pointer() not in existing]
    rigs = [o for o in new if o.type == "ARMATURE"]
    for o in new:
        if o.type != "MESH":
            continue
        if classic:
            for mod in o.modifiers:
                if mod.type == "ARMATURE":
                    mod.use_deform_preserve_volume = True
            o["avatar_preview"] = "Classic · 静置修形及预览蒙皮" if rest_fit else "Classic · 预览蒙皮"
        for slot in o.material_slots:
            tree = material_tree(slot.material)
            if tree is not None:
                image = next((v for v in tree.nodes if v.type=="TEX_IMAGE" and v.image), None)
                if image:
                    tree.nodes.active = image
    if len(rigs) == 1:
        if classic and rest_fit:
            rigs[0]["avatar_fit"] = True
        select(rigs[0])
        if screen() and any(a.type=="VIEW_3D" for a in screen().areas):
            focus(rigs[0],"three","off",True)
    return {"added":[o.name for o in new],"rigs":[r.name for r in rigs],"rest_fit":bool(rest_fit),
            "importer":importer, **versions()}


def number(x, lo, hi):
    need(type(x) in (int,float) and math.isfinite(x) and lo<=x<=hi, f"数值需要在 {lo} 到 {hi} 之间")
    return x


def frame(x):
    need(type(x) is int and 0 <= x <= 1048574, "帧号需为 0 至 1048574 的整数")
    return x


def values(data):
    need(isinstance(data,dict) and set(data) <= {"rot","loc","scale"} and data, "需要 rot、loc 或 scale")
    out = {}
    for field, v in data.items():
        need(isinstance(v,list) and len(v)==3, field+" 需要三个数值")
        for x in v:
            number(x, .0001 if field=="scale" else -3600, 100 if field=="scale" else 3600)
        if field == "rot":
            out["quat"] = Euler(tuple(math.radians(x) for x in v), "XYZ").to_quaternion()
        else:
            out[field] = Vector(v)
    return out


def assign(t, data, key=None):
    for k,v in data.items():
        if k == "quat":
            if t.rotation_mode == "QUATERNION":
                attr = "rotation_quaternion"
            elif t.rotation_mode == "AXIS_ANGLE":
                attr = "rotation_axis_angle"
                axis, angle = v.to_axis_angle()
                v = (angle,*axis)
            else:
                attr = "rotation_euler"
                v = v.to_euler(t.rotation_mode, t.rotation_euler)
        else:
            attr = "location" if k=="loc" else "scale"
        setattr(t, attr, v)
        if key is not None:
            need(t.keyframe_insert(data_path=attr, frame=key, group=t.name), "关键帧写入失败")


def transform(t):
    if t.rotation_mode == "QUATERNION":
        q = t.rotation_quaternion
    elif t.rotation_mode == "AXIS_ANGLE":
        v = t.rotation_axis_angle
        q = Quaternion(v[1:], v[0])
    else:
        q = t.rotation_euler.to_quaternion()
    return {"loc":list(t.location), "rot":[round(math.degrees(a),4) for a in q.to_euler("XYZ")],
            "scale":list(t.scale)}


def pending():
    global _preview
    if _preview:
        try:
            entry = _preview
            rig = bpy.data.objects.get(entry["rig"])
            if rig and rig.animation_data and rig.animation_data.action == entry["temp"]:
                return entry
        except ReferenceError:
            pass
        _preview = None
    return None


def forget():
    global _preview, status
    _preview = None
    status = ""


def begin(rig, empty):
    global _preview
    if pending():
        need(_preview["rig"]==rig.name, "请先保留或还原另一个骨架的预览")
        if empty:
            finish(False)
        else:
            need(rig.animation_data.action_slot == _preview["selected"],
                 "预览动作槽已切换，请先还原或保留当前动作")
            return
    sc = bpy.context.scene
    anim = rig.animation_data_create()
    need(not anim.use_tweak_mode, "请先退出 NLA 编辑模式")
    original = anim.action
    slot = anim.action_slot
    temp = original.copy() if original and not empty else bpy.data.actions.new("Avatar Preview")
    # A shared Action can have slots for multiple characters. Copy only the binding
    # of this rig, and give a new preview its own slot before the first key.
    try:
        if not empty and slot is not None:
            selected = next((s for s in temp.slots if s.identifier == slot.identifier), None)
            need(selected is not None, "复制动作时找不到原骨架的动作槽")
        else:
            selected = temp.slots.new(rig.id_type, rig.name)
        state = dict(rig=rig.name, temp=temp, original=original, slot=slot, selected=selected, scene=sc,
                     bounds=(sc.frame_start, sc.frame_end, sc.frame_current, sc.use_preview_range),
                     basis={b.name:(b.rotation_mode,b.matrix_basis.copy()) for b in rig.pose.bones})
        anim.action = temp
        anim.action_slot = selected
        need(anim.action_slot == selected, "无法绑定预览动作槽")
    except Exception:
        if anim.action == temp:
            anim.action = original
            if original is not None:
                anim.action_slot = slot
        if temp.users == 0:
            bpy.data.actions.remove(temp)
        raise
    _preview = state
    if empty:
        for b in rig.pose.bones:
            b.matrix_basis = Matrix.Identity(4)


def finish(keep):
    global _preview
    data = pending()
    need(data is not None, "没有可处理的临时动作")
    rig = obj(data["rig"])
    sc = data["scene"]
    need(sc==bpy.context.scene, "请切回创建预览的场景")
    playback(False)
    temp = data["temp"]
    if keep:
        # Preserve the previous action after the new one takes its slot.
        old = data["original"]
        if old and not old.users and not old.library:
            old.use_fake_user = True
    else:
        anim = rig.animation_data
        anim.action = data["original"]
        if data["original"] is not None:
            anim.action_slot = data["slot"]
        for name,(mode,matrix) in data["basis"].items():
            b = rig.pose.bones.get(name)
            if b:
                b.rotation_mode = mode
                b.matrix_basis = matrix
        start,end,current,use = data["bounds"]
        sc.frame_start,sc.frame_end = start,end
        sc.use_preview_range = use
        sc.frame_set(current)
        if temp.users == 0:
            bpy.data.actions.remove(temp)
    _preview = None
    return {"rig":rig.name,"kept":keep}


def animate(rig, label, keys, start, end, paused):
    playback(False)
    begin(rig, True)
    try:
        sc = bpy.context.scene
        action = rig.animation_data.action
        action.name = "Avatar · " + label
        for f,pose in keys:
            for name,channels in pose.items():
                bone = rig.pose.bones[name]
                if "quat" in channels:
                    bone.rotation_mode = "QUATERNION"
                assign(bone, channels, f)
        sc.use_preview_range = False
        sc.frame_start,sc.frame_end = start,end
        sc.frame_set(start)
        if not paused and screen():
            playback(True)
        return {"rig":rig.name, "action":action.name, "start":start, "end":end, "playing":playing()}
    except Exception:
        finish(False)
        raise


def bone(rig, name):
    pb = rig.pose.bones.get(name)
    need(pb is not None, f"骨架 {rig.name} 没有 {name}")
    return pb


def clip(rig, cmd):
    frames = cmd.get("keys")
    need(isinstance(frames,list) and 1<=len(frames)<=600, "需要 1 到 600 组关键帧")
    items = []
    count = 0
    for entry in frames:
        f = frame(entry["frame"])
        need(not items or f>items[-1][0], "帧号需要递增")
        need(isinstance(entry["bones"],dict) and entry["bones"], "缺少骨骼数据")
        count += len(entry["bones"])
        need(count<=6000, "单次最多 6000 个骨骼关键帧")
        pose = {bone(rig,n).name:values(opts) for n,opts in entry["bones"].items()}
        items.append((f,pose))
    return animate(rig, str(cmd.get("name","自定义动作"))[:48], items, items[0][0],
                   items[-1][0], cmd.get("paused",False))


def dispatch(cmd):
    need(isinstance(cmd,dict), "命令需要 JSON 对象")
    op = cmd.get("op")
    ctx = bpy.context
    sc = ctx.scene
    if op == "scene":
        info = pending()
        objects = []
        for o in ctx.view_layer.objects:
            row = dict(name=o.name,type=o.type,visible=o.visible_get(),**transform(o))
            if o.type=="ARMATURE":
                row["bones"] = len(o.data.bones)
                row["rest_fit"] = bool(o.get("avatar_fit"))
                anim = o.animation_data
                row["action"] = anim.action.name if anim and anim.action else None
                row["action_slot"] = anim.action_slot.identifier if anim and anim.action_slot else None
            if o.type=="MESH":
                row["vertices"] = len(o.data.vertices)
                rig = o.find_armature()
                row["rig"] = rig.name if rig else None
                shapes = o.data.shape_keys
                if shapes:
                    row["shapes"] = {s.name:s.value for s in shapes.key_blocks[1:]}
            objects.append(row)
        return dict(**versions(),scene=sc.name,frame=sc.frame_current,start=sc.frame_start,end=sc.frame_end,
                    fps=sc.render.fps/sc.render.fps_base,playing=playing(),objects=objects,
                    active=ctx.object.name if ctx.object else None,preview=info["rig"] if info else None)
    if op == "bones":
        rig = target(cmd.get("rig"))
        pattern = cmd.get("match","").casefold()
        return {"rig":rig.name, "landmarks":{k:v.name for k,v in humanoid(rig).items()},
                "bones":[dict(name=p.name, parent=p.parent.name if p.parent else None,
                              head=list(rig.matrix_world@p.head),tail=list(rig.matrix_world@p.tail),**transform(p))
                         for p in rig.pose.bones if pattern in p.name.casefold()]}
    if op in ("play","pause","frame"):
        if op=="frame":
            f = frame(cmd["frame"])
        playback(op=="play")
        if op=="frame":
            sc.frame_set(f)
        return {"frame":sc.frame_current,"playing":playing()}
    if op == "view":
        o = obj(cmd["object"]) if "object" in cmd else target()
        return focus(o, cmd.get("direction","three"),cmd.get("bones"))
    if op == "select":
        o = obj(cmd["object"])
        select(o)
        return {"object":o.name}
    if op in ("keep","restore"):
        return finish(op=="keep")
    if op=="load":
        return load(cmd["path"],cmd.get("rest_fit"))
    need(ctx.mode in {"OBJECT","POSE"}, "请先退出编辑或绘制模式")
    if op=="motion":
        rig = target(cmd.get("rig"))
        entry = next((row for row in MOTIONS if row[0]==cmd["name"]), None)
        need(entry, "未知预设")
        count = cmd.get("frames",max(12, round(entry[2]*sc.render.fps/sc.render.fps_base)))
        need(type(count) is int and 12<=count<=600, "循环帧数需要在 12 到 600 之间")
        gain = number(cmd.get("strength",1.),.1,1.5)
        keys = list(samples(rig,entry[0],count,gain))
        return animate(rig,entry[1],keys,1,count,cmd.get("paused",False))
    if op=="clip":
        return clip(target(cmd.get("rig")),cmd)
    key = frame(cmd["key"]) if "key" in cmd else None
    if op in ("pose","transform"):
        data = values({k:cmd[k] for k in ("rot","loc","scale") if k in cmd})
        if op=="pose":
            rig = target(cmd.get("rig"))
            t = bone(rig,cmd["bone"])
            if key is not None and pending():
                need(_preview["rig"]==rig.name,"请先处理另一个预览")
        else:
            t = obj(cmd["object"])
        playback(False)
        if op=="pose" and key is not None:
            begin(rig,False)
        if key is not None:
            sc.frame_set(key)
        assign(t,data,key)
        ctx.view_layer.update()
        return dict(name=t.name,frame=sc.frame_current,key=key,**transform(t))
    if op=="morph":
        o = obj(cmd["object"])
        need(o.type=="MESH" and o.data.shape_keys, "当前网格没有形态键")
        keys = o.data.shape_keys.key_blocks
        shape = keys.get(cmd["shape"])
        need(shape and shape != keys[0], "请选择非基形的形态键")
        value = number(cmd["value"],shape.slider_min,shape.slider_max)
        playback(False)
        if key is not None:
            sc.frame_set(key)
        shape.value = value
        if key is not None:
            need(shape.keyframe_insert(data_path="value",frame=key), "表情关键帧写入失败")
        return dict(object=o.name,shape=shape.name,value=shape.value,key=key)
    raise ValueError("未知操作 " + str(op))
