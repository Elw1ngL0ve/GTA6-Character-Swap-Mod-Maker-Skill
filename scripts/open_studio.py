"""Entry point for a fresh Blender process. See references/blender.md."""
import argparse
from pathlib import Path
import sys
import traceback

def add_options(parser):
    parser.add_argument("--model", type=Path, help="local GLB, glTF or FBX file")
    parser.add_argument("--rest-fit", type=Path, help="matching optional local Classic HD rest table")
    parser.add_argument("--connect", action="store_true", help="allow local AI control of this new window")
    parser.add_argument("--motion", choices=("idle","walk","run","squat","wave"))
    parser.add_argument("--chinese", action="store_true")


def launch(blender, model, rest_fit, motion, chinese, connect):
    """Run from normal Python. Only the child imports bpy."""
    import subprocess
    from blender_runtime import resolve_blender

    binary = resolve_blender(blender)
    args = [binary, "--factory-startup", "--disable-autoexec", "--python", Path(__file__).resolve(), "--"]
    if (motion or rest_fit) and not model:
        raise ValueError("--motion and --rest-fit require --model")
    if model:
        model = model.expanduser().resolve(strict=True)
        if not model.is_file() or model.suffix.lower() not in (".glb", ".gltf", ".fbx"):
            raise ValueError("Choose a GLB, glTF or FBX file")
        args.extend(["--model", model])
    if rest_fit:
        if model.suffix.lower() != ".glb":
            raise ValueError("--rest-fit requires the matching Classic HD GLB")
        args.extend(["--rest-fit", rest_fit.expanduser().resolve(strict=True)])
    if motion:
        args.extend(["--motion", motion])
    if chinese:
        args.append("--chinese")
    if connect:
        args.append("--connect")
    process = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL)
    return {"pid":process.pid, "executable":str(binary), "connect_requested":connect}


def main():
    import bpy
    import addon_utils

    # A factory scene can already be marked dirty during Blender CLI startup.
    startup = sys.argv[:sys.argv.index("--")] if "--" in sys.argv else sys.argv
    if "--factory-startup" not in startup or bpy.data.filepath or "--python" not in startup:
        raise RuntimeError("Start Avatar Studio in a fresh --factory-startup process.")
    parser = argparse.ArgumentParser()
    add_options(parser)
    opts = parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    # Only the new launcher's untouched factory scene is initialized.
    if {(o.name,o.type) for o in bpy.data.objects} == {("Cube","MESH"),("Light","LIGHT"),("Camera","CAMERA")}:
        bpy.ops.wm.read_factory_settings(use_empty=True)
    addons = Path(__file__).resolve().parents[1] / "blender"
    sys.path.insert(0, str(addons))
    studio = addon_utils.enable("gta6_avatar_studio", default_set=False, persistent=True)
    if studio is None:
        raise RuntimeError("Cannot load gta6_avatar_studio")
    prefs = bpy.context.preferences.view
    prefs.show_splash = False
    if opts.chinese:
        try:
            prefs.language = "zh_HANS"
            prefs.use_translate_interface = True
            prefs.use_translate_tooltips = True
        except (TypeError,AttributeError):
            pass

    def sidebar():
        for area in bpy.context.screen.areas:
            if area.type != "VIEW_3D":
                continue
            region = next((r for r in area.regions if r.type=="UI"),None)
            if region and hasattr(region,"active_panel_category"):
                try:
                    with bpy.context.temp_override(area=area,region=region):
                        region.active_panel_category = "GTA6"
                except (AttributeError,TypeError,RuntimeError):
                    pass
            area.tag_redraw()
        return None

    def setup():
        try:
            for area in bpy.context.screen.areas:
                if area.type == "VIEW_3D":
                    area.spaces.active.show_region_ui = True
            if opts.connect:
                studio.bridge.start()
            if opts.model:
                imported = studio.control.load(opts.model,opts.rest_fit)
                if opts.motion:
                    if len(imported["rigs"]) != 1:
                        raise ValueError("预设需要一个目标骨架，请在侧栏选择骨架")
                    result = studio.control.dispatch({"op":"motion","name":opts.motion,"rig":imported["rigs"][0]})
                    studio.control.status = result["action"]
                else:
                    studio.control.status = "已导入 " + opts.model.name
            else:
                studio.control.status = "请导入 GLB、glTF 或 FBX 模型"
        except Exception as exc:
            studio.control.status = str(exc)
            traceback.print_exc()
        bpy.app.timers.register(sidebar,first_interval=.5)
        return None
    bpy.app.timers.register(setup,first_interval=.35)


if __name__ == "__main__":
    main()
