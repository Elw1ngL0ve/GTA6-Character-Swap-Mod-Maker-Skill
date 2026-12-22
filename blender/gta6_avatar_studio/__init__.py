"""Avatar Studio for Blender. No background listener until explicitly connected."""
bl_info = {
    "name":"GTA6 Avatar Studio",
    "author":"GTA6 Character Swap Mod Maker Skill",
    "version":(1,1,0),
    "blender":(4,5,0),
    "location":"3D Viewport > Sidebar > GTA6",
    "description":"AI 场景控制、骨架调姿、动作与表情预览",
    "category":"Animation",
}

import atexit
import bpy
from bpy.app.handlers import persistent
from bpy.props import StringProperty, FloatProperty, PointerProperty, IntProperty
from bpy_extras.io_utils import ImportHelper

from . import control, bridge
from .motion import MOTIONS


class GTA6_OT_connection(bpy.types.Operator):
    bl_idname = "gta6.connection"
    bl_label = "连接或断开本机 AI"
    bl_description = "允许本机通过限定的场景命令操作此窗口。打开其他文件时自动断开"

    def execute(self, context):
        try:
            if bridge.folder:
                bridge.stop()
                control.status = "已断开"
            else:
                bridge.start()
                control.status = "等待本机指令"
            control.redraw()
            return {"FINISHED"}
        except Exception as exc:
            self.report({"ERROR"},str(exc))
            return {"CANCELLED"}


class GTA6_OT_import(bpy.types.Operator, ImportHelper):
    bl_idname = "gta6.import_glb"
    bl_label = "导入 GLB / glTF / FBX"
    bl_options = {"REGISTER","UNDO"}
    filename_ext = ""
    filter_glob: StringProperty(default="*.glb;*.gltf;*.fbx",options={"HIDDEN"})

    def execute(self, context):
        try:
            result = control.load(self.filepath)
            control.status = "已导入 " + str(len(result["added"])) + " 个对象"
            return {"FINISHED"}
        except Exception as exc:
            self.report({"ERROR"},str(exc))
            return {"CANCELLED"}


class GTA6_OT_preview(bpy.types.Operator):
    bl_idname = "gta6.preview"
    bl_label = "预览动作"
    bl_options = {"UNDO"}
    action: StringProperty(options={"SKIP_SAVE"})

    def execute(self, context):
        try:
            if self.action in ("restore","keep"):
                control.finish(self.action=="keep")
                control.status = "已还原" if self.action=="restore" else "动作已保留在当前场景"
            else:
                wm = context.window_manager
                cmd = dict(op="motion",name=self.action,strength=wm.ga_strength)
                if wm.ga_frames:
                    cmd["frames"] = wm.ga_frames
                result = control.dispatch(cmd)
                control.status = result["action"]
            control.redraw()
            return {"FINISHED"}
        except Exception as exc:
            self.report({"ERROR"},str(exc))
            return {"CANCELLED"}


class GTA6_OT_display(bpy.types.Operator):
    bl_idname = "gta6.display"
    bl_label = "控制视图与时间轴"
    option: StringProperty(options={"SKIP_SAVE"})

    def execute(self, context):
        try:
            action = self.option
            if action=="play":
                control.playback(not control.playing())
            elif action=="pose":
                control.playback(False)
                rig = control.target()
                if context.mode == "POSE":
                    bpy.ops.object.mode_set(mode="OBJECT")
                else:
                    control.select(rig)
                    control.focus(rig,"current","on")
                    bpy.ops.object.mode_set(mode="POSE")
            elif action in ("on","off"):
                control.focus(control.target(),"current",action)
            else:
                control.focus(control.target(),action)
            return {"FINISHED"}
        except Exception as exc:
            self.report({"ERROR"},str(exc))
            return {"CANCELLED"}


class GTA6_PT_studio(bpy.types.Panel):
    bl_idname = "GTA6_PT_studio"
    bl_label = "角色动作工作台"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "GTA6"

    def draw(self, context):
        layout = self.layout
        wm = context.window_manager
        sc = context.scene
        online = bool(bridge.folder)
        row = layout.row(align=True)
        row.scale_y = 1.25
        row.operator("gta6.connection",text="断开 AI 控制" if online else "允许 AI 控制",
                     icon="LINKED" if online else "UNLINKED",depress=online)
        if online:
            layout.label(text="本机 · "+bridge.folder.name, icon="DESKTOP")
        if control.status:
            layout.label(text=control.status[:45],icon="INFO")
        layout.separator()
        layout.operator("gta6.import_glb",icon="FILE_FOLDER")
        layout.prop(wm,"ga_target",text="骨架")
        try:
            rig = control.target()
        except ValueError:
            layout.label(text="导入模型或指定已有骨架")
            return
        layout.label(text=f"{rig.name}  ·  {len(rig.data.bones)} 根骨骼",icon="ARMATURE_DATA")
        if rig.get("avatar_fit"):
            layout.label(text="已应用 Classic 静置修形",icon="CHECKMARK")
        layout.label(text="Blender 预览蒙皮 · 非游戏实时权重",icon="INFO")
        row = layout.row(align=True)
        row.operator("gta6.display",text="正面").option="front"
        row.operator("gta6.display",text="侧面").option="right"
        row.operator("gta6.display",text="背面").option="back"
        row.operator("gta6.display",text="斜视").option="three"
        bones = context.space_data.overlay.show_bones and rig.show_in_front
        row = layout.row(align=True)
        row.operator("gta6.display",text="隐藏骨架" if bones else "显示骨架",
                     icon="HIDE_ON" if bones else "HIDE_OFF").option="off" if bones else "on"
        row.operator("gta6.display",text="退出调姿" if context.mode=="POSE" else "手动调姿",
                     icon="BONE_DATA").option="pose"

        layout.separator()
        layout.label(text="动作预览",icon="ACTION")
        col = layout.column(align=True)
        col.prop(wm,"ga_strength",text="幅度",slider=True)
        col.prop(wm,"ga_frames",text="周期帧数" if wm.ga_frames else "自动周期")
        grid = layout.grid_flow(columns=2,even_columns=True,align=True)
        grid.scale_y=1.18
        for code,title,_ in MOTIONS:
            grid.operator("gta6.preview",text=title).action=code
        row = layout.row(align=True)
        playing = control.playing()
        row.operator("gta6.display",text="暂停" if playing else "播放",icon="PAUSE" if playing else "PLAY").option="play"
        row.prop(sc,"frame_current",text="帧")
        info = control.pending()
        if info:
            layout.label(text="预览中 · "+info["temp"].name, icon="TIME")
            row = layout.row(align=True)
            row.operator("gta6.preview",text="还原",icon="LOOP_BACK").action="restore"
            row.operator("gta6.preview",text="保留动作",icon="CHECKMARK").action="keep"
        layout.separator()
        layout.label(text="切换预设会替换临时动作")
        layout.label(text="0 帧按场景帧率自动计算")


@persistent
def before_load(*args):
    bridge.stop()
    control.forget()


CLASSES = (bridge.GTA6_OT_apply_request, GTA6_OT_connection, GTA6_OT_import,
           GTA6_OT_preview, GTA6_OT_display, GTA6_PT_studio)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    wm = bpy.types.WindowManager
    wm.ga_target = PointerProperty(type=bpy.types.Object, name="目标骨架",
                                   poll=lambda self,o:o.type=="ARMATURE",options={"SKIP_SAVE"})
    wm.ga_strength = FloatProperty(name="动作幅度",default=1.,min=.1,max=1.5,precision=2,
                                   description="下一次生成预览时应用")
    wm.ga_frames = IntProperty(name="周期帧数",default=0,min=0,max=600,
                                description="0 使用推荐周期，手动设置 12 到 600 帧")
    bpy.app.handlers.load_pre.append(before_load)
    atexit.register(bridge.close)


def unregister():
    before_load()
    atexit.unregister(bridge.close)
    if before_load in bpy.app.handlers.load_pre:
        bpy.app.handlers.load_pre.remove(before_load)
    for name in ("ga_target","ga_strength","ga_frames"):
        delattr(bpy.types.WindowManager,name)
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
