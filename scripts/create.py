"""Create a separate VIper project for one lead. Never writes into a game."""
import argparse
import io
import json
from pathlib import Path
import shutil
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
CAP = 32 * 1024 * 1024


def require(condition, message):
    if not condition:
        raise ValueError(message)


def asset(path, texture):
    """Fast path for a single, already skinned and atlased glTF 2 binary."""
    require(path.suffix.lower() == ".glb" and 32 <= path.stat().st_size <= CAP,
            "use a skinned GLB up to 32 MiB or use --blender")
    data = path.read_bytes()
    magic, version, length, size, kind = struct.unpack_from("<4sIII4s", data)
    require((magic, version, length, kind) == (b"glTF", 2, len(data), b"JSON"), "bad GLB header")
    doc = json.loads(data[20:20+size])
    n, kind = struct.unpack_from("<I4s", data, 20+size)
    binary = memoryview(data)[28+size:]
    require(kind == b"BIN\0" and n == len(binary) and len(doc["buffers"]) == 1
            and "uri" not in doc["buffers"][0], "embed one GLB buffer")
    require(len(doc.get("skins", [])) == 1 and doc["skins"][0].get("joints")
            and "inverseBindMatrices" in doc["skins"][0], "one bound skeleton required")
    require(len(doc["meshes"]) == 1 and any(x.get("mesh") == 0 and x.get("skin") == 0 for x in doc["nodes"]),
            "join meshes and bind a single mesh node, or use --blender")
    parts = doc["meshes"][0]["primitives"]
    require(len(parts) == 1, "use --blender to merge submeshes and materials")
    part = parts[0]
    require(part.get("mode", 4) == 4 and "indices" in part and
            {"POSITION","NORMAL","TEXCOORD_0","JOINTS_0","WEIGHTS_0"} <= set(part["attributes"])
            and "JOINTS_1" not in part["attributes"] and not part.get("extensions"),
            "need indexed, uncompressed, UV-mapped triangles with at most four bone influences")
    if texture is not None and texture.suffix.lower() == ".tex":
        require(texture.stat().st_size <= 4096**2*4+8, "texture too large")
        tex = texture.read_bytes()
        w, h = struct.unpack_from("<II", tex)
        require(0 < w <= 4096 and 0 < h <= 4096 and len(tex) == 8+4*w*h, "invalid RGBA8 TEX")
        return data, tex
    from PIL import Image
    if texture is not None:
        image = texture
    else:
        require("material" in part, "provide --texture color.png")
        pbr = doc["materials"][part["material"]].get("pbrMetallicRoughness", {})
        base = pbr.get("baseColorTexture")
        require(base and not base.get("extensions") and base.get("texCoord", 0) == 0
                and pbr.get("baseColorFactor", [1]*4) == [1]*4, "bake color to UV0, then pass --texture")
        pic = doc["images"][doc["textures"][base["index"]]["source"]]
        require("bufferView" in pic, "supply external --texture or embed a PNG/JPEG in the GLB")
        view = doc["bufferViews"][pic["bufferView"]]
        start = view.get("byteOffset", 0)
        end = start + view["byteLength"]
        require(view["buffer"] == 0 and 0 <= start < end <= n, "invalid image view")
        image = io.BytesIO(binary[start:end])
    with Image.open(image) as im:
        require(0 < im.width <= 4096 and 0 < im.height <= 4096, "texture limit is 4096 per side")
        return data, struct.pack("<II", *im.size) + im.convert("RGBA").tobytes()


def manifest(target, sdk):
    text = (ROOT/"templates/viper/Cargo.toml").read_text("utf8").replace("avatar_TARGET", "avatar_"+target)
    if sdk:
        for name in ("viper","viper-rt"):
            path = (sdk/"crates"/name).resolve()
            require((path/"Cargo.toml").is_file(), f"missing SDK crate {path}")
            prefix = name + " = { git = "
            old = next(line for line in text.splitlines() if line.startswith(prefix))
            text = text.replace(old, name + " = { path = " + json.dumps(path.as_posix(), ensure_ascii=False) + " }")
    return text


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("target", choices=("lucia","jason"))
    p.add_argument("out", type=Path, help="new project directory")
    p.add_argument("--model",type=Path)
    p.add_argument("--texture",type=Path,help="baked base color, or a raw width/height/RGBA8 .tex")
    p.add_argument("--sdk",type=Path,help="use a compatible local VIper source tree")
    tool = p.add_mutually_exclusive_group()
    tool.add_argument("--blender",type=Path,help="use Blender extraction with an executable path or auto")
    tool.add_argument("--bpy-python",type=Path,help="Python with matching bpy (4.5 LTS or 5.x) and NumPy")
    p.add_argument("--settings",type=Path,help="Blender mesh, bone and material settings")
    p.add_argument("--meshopt",type=Path,default=ROOT/"node_modules/meshoptimizer/index.js")
    p.add_argument("--faces",type=int,default=9000,help="Blender route triangle target")
    args = p.parse_args()
    out = args.out.resolve()
    require(not out.exists(), "choose an unused output directory")
    convert_model = args.blender or args.bpy_python
    require(not args.texture or (args.model and not convert_model), "--texture is for the direct GLB route")
    require(not args.settings or convert_model, "use --settings with --blender or --bpy-python")
    require(not convert_model or args.model, "Blender extraction needs --model")
    target = args.target
    preset = ROOT/"presets"/target
    spec = json.loads((preset/"project.json").read_text("utf8"))
    cargo = manifest(target, args.sdk)
    payload = None
    if args.model and not convert_model:
        payload = asset(args.model, args.texture)
    if args.blender:
        from blender_runtime import resolve_blender
        args.blender = resolve_blender(args.blender)
    out.mkdir(parents=True)
    if convert_model:
        from biped import convert
        payload = convert(args, out/"work")
    plugin = out/"plugin"
    shutil.copytree(ROOT/"templates/viper", plugin, ignore=shutil.ignore_patterns("Cargo.toml","keys.toml","target",".git"))
    (plugin/"Cargo.toml").write_text(cargo,"utf8")
    shutil.copyfile(preset/"target.rs",plugin/"src/target.rs")
    shutil.copyfile(preset/"project.json",out/"project.json")
    models = out/"mods/models"
    models.mkdir(parents=True)
    shutil.copyfile(ROOT/"templates/viper/keys.toml",models.parent/("avatar_"+target+".toml"))
    alternate = out/"alternative"
    alternate.mkdir()
    shutil.copyfile(preset/"viper_model_replacement.toml",alternate/"viper_model_replacement.toml")
    if payload:
        (models/spec["source"]).write_bytes(payload[0])
        (models/spec["texture"]).write_bytes(payload[1])
    print(f"{target} {spec['model_id']} | project: {out}")
    print("Assets prepared." if payload else "Source only. Add " + spec["source"] + " and " + spec["texture"] + " to mods/models.")
    print("Pick ONE route: compile plugin/ OR use alternative/ with Model Replacement. No game files installed.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, IndexError, ImportError, struct.error) as exc:
        sys.exit(f"STOP: {exc}")
