"""Single-window file mailbox. All Blender calls run on the UI thread."""
import json
import os
from pathlib import Path
import re
import time
import uuid

import bpy
from . import control

ROOT = Path(os.getenv("LOCALAPPDATA") or (Path.home()/".cache")) / "GTA6Avatar" / "blender"
folder = None
window_id = 0
last_beat = 0.
inflight = None
reply = None


def write(path, data):
    temp = path.with_suffix(".writing")
    temp.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False), "utf8")
    temp.replace(path)


def start():
    global folder, window_id, last_beat
    if folder is not None:
        return
    win = bpy.context.window
    control.need(win, "请在 Blender 窗口中连接")
    ROOT.mkdir(parents=True, exist_ok=True, mode=0o700)
    target = ROOT / (str(os.getpid())+"-"+uuid.uuid4().hex[:8])
    target.mkdir(mode=0o700)
    write(target/"session.json", dict(protocol=1,id=target.name,scene=win.scene.name,**control.versions(),
                                      file=bpy.path.basename(bpy.data.filepath) or "未保存",pid=os.getpid()))
    window_id = win.as_pointer()
    folder = target
    last_beat = time.monotonic()
    bpy.app.timers.register(poll, first_interval=.1)


def close():
    global folder,window_id
    old,folder = folder,None
    window_id = 0
    if old:
        try:
            (old/"session.json").unlink(missing_ok=True)
            old.rmdir()
        except OSError:
            pass


def stop():
    if bpy.app.timers.is_registered(poll):
        bpy.app.timers.unregister(poll)
    close()


class GTA6_OT_apply_request(bpy.types.Operator):
    bl_idname = "gta6.apply_request"
    bl_label = "AI 编辑场景"
    bl_options = {"INTERNAL","UNDO"}

    def execute(self, context):
        global reply
        if inflight is None:
            return {"CANCELLED"}
        try:
            reply = {"ok":True, "result":control.dispatch(inflight)}
            return {"FINISHED"}
        except Exception as exc:
            reply = {"ok":False,"error":str(exc)}
            return {"CANCELLED"}


def handle(path, win):
    global inflight,reply
    # Claim before reading so that a timed-out client can cancel an unclaimed command.
    working = path.with_suffix(".busy")
    path.replace(working)
    reply = None
    try:
        control.need(working.stat().st_size <= 1048576, "命令过大")
        message = json.loads(working.read_text("utf8"))
        if not time.time() <= message["expires"] <= time.time()+181:
            raise ValueError("命令已过期")
        inflight = message["request"]
        op = inflight.get("op")
        overrides = {"window":win}
        areas = [a for a in win.screen.areas if a.type=="VIEW_3D"]
        if areas:
            area = max(areas,key=lambda a:a.width*a.height)
            overrides.update(area=area, region=next(r for r in area.regions if r.type=="WINDOW"))
        with bpy.context.temp_override(**overrides):
            if op in {"pose","transform","morph","load","motion","keep","restore","clip"}:
                bpy.ops.gta6.apply_request("EXEC_DEFAULT")
                control.need(reply is not None, "操作未执行")
            else:
                reply = {"ok":True,"result":control.dispatch(inflight)}
        control.status = ("AI · " + str(op)) if reply["ok"] else reply["error"]
    except Exception as exc:
        control.status = str(exc)
        reply = {"ok":False,"error":str(exc)}
    finally:
        inflight = None
        working.unlink(missing_ok=True)
    write(path.with_suffix(".reply"), reply)
    reply = None
    control.redraw()


def poll():
    global last_beat
    if folder is None:
        return None
    try:
        wm = bpy.context.window_manager
        win = next((w for w in wm.windows if w.as_pointer()==window_id),None)
        if win is None:
            close()
            return None
        if time.monotonic()-last_beat > 2:
            (folder/"session.json").touch(exist_ok=True)
            last_beat = time.monotonic()
            for file in folder.glob("*.reply"):
                if re.fullmatch(r"[a-f0-9]{32}\.reply",file.name) and time.time()-file.stat().st_mtime>240:
                    file.unlink(missing_ok=True)
        if wm.is_interface_locked or bpy.app.is_job_running("RENDER"):
            return .35
        requests = [f for f in folder.glob("*.ask") if re.fullmatch(r"[a-f0-9]{32}\.ask",f.name)
                    and not f.is_symlink()]
        if requests:
            handle(min(requests,key=lambda f:f.stat().st_mtime_ns), win)
    except FileNotFoundError:
        if folder and not folder.exists():
            close()
            return None
    except Exception as exc:
        control.status = str(exc)
        return .4
    return .08
