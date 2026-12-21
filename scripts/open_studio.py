"""Entry point for a fresh Blender process. See references/blender.md."""
import argparse
from pathlib import Path
import sys
import traceback

import bpy
import addon_utils


def main():
    # A factory scene can already be marked dirty during Blender CLI startup.
    startup = sys.argv[:sys.argv.index("--")] if "--" in sys.argv else sys.argv
    if "--factory-startup" not in startup or bpy.data.filepath or "--python" not in startup:
        raise RuntimeError("Start Avatar Studio in a fresh --factory-startup process.")
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", type=Path)
    parser.add_argument("--rest-fit", type=Path, help="matching optional local Classic HD rest table")
    parser.add_argument("--connect", action="store_true")
    parser.add_argument("--motion", choices=("idle","walk","run","squat","wave"))
    parser.add_argument("--chinese", action="store_true")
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
                studio.control.load(opts.model,opts.rest_fit)
                if opts.motion:
                    result = studio.control.dispatch({"op":"motion","name":opts.motion})
                    studio.control.status = result["action"]
            else:
                studio.control.status = "请导入 GLB 模型"
        except Exception as exc:
            studio.control.status = str(exc)
            traceback.print_exc()
        bpy.app.timers.register(sidebar,first_interval=.5)
        return None
    bpy.app.timers.register(setup,first_interval=.35)


if __name__ == "__main__":
    main()
