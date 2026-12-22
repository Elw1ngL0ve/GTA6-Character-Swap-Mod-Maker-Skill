"""Inspect a source, export Classic assets, or stage a pinned 313 preview."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from native import audit, check, sha, stage
from build_guest import LAB, BASE, SYSROOT, TOOL
from blender_runtime import resolve_blender

HERE = Path(__file__).resolve().parent
MESHOPT = Path(os.environ.get("MESHOPT", HERE.parent/"node_modules/meshoptimizer/index.js"))


def save(file, obj):
    with file.open("x",encoding="utf8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)


def extraction_command(blender, bpy_python, source, work, mode):
    script = HERE/"extract.py"
    if bpy_python:
        cmd = [bpy_python.resolve(strict=True), "-I", "-B", script]
    else:
        binary = resolve_blender(blender, fallback=LAB/"blender.exe")
        cmd = [binary, "-b", "-t", "1", "--factory-startup", "--disable-autoexec",
               "--python-exit-code", "1", "--python", script]
    return [*cmd, "--", source, work, mode, work/"settings.json"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base",type=Path,default=BASE,help="313.1 payload containing Files/Models and Source")
    tool = parser.add_mutually_exclusive_group()
    tool.add_argument("--blender", type=Path, help="Blender executable or auto (default)")
    tool.add_argument("--bpy-python", type=Path, help="Python with matching bpy (4.5 LTS or 5.x) and NumPy")
    parser.add_argument("--meshopt",type=Path,default=MESHOPT,help="trusted local meshoptimizer CommonJS entry point")
    commands = parser.add_subparsers(dest="mode",required=True)
    commands.add_parser("doctor")
    for cmd in ("inspect","classic","prepare"):
        sub = commands.add_parser(cmd)
        sub.add_argument("source",type=Path)
        sub.add_argument("out",type=Path,help="new, unused preview directory")
        if cmd != "inspect":
            sub.add_argument("--settings",type=Path)
        if cmd == "classic":
            sub.add_argument("--rig", type=Path, required=True, help="local Classic HD Tifa00_0.glb, rig only")
        if cmd == "prepare":
            sub.add_argument("--build",action="store_true",help="also run the offline guest compiler with local defaults")
    v = commands.add_parser("verify")
    v.add_argument("models",type=Path)
    args = parser.parse_args()
    base = args.base.resolve()
    if args.mode == "doctor":
        if args.bpy_python:
            print("OK" if args.bpy_python.is_file() else "MISSING", "bpy-python", args.bpy_python)
        else:
            try:
                print("OK blender", resolve_blender(args.blender, fallback=LAB/"blender.exe"))
            except ValueError as exc:
                print("MISSING blender", exc)
        items = {"meshoptimizer":args.meshopt, "node":shutil.which("node"),
                 "template":base/"Files/Models/Tifa00_0.glb", "sources":base/"Source/Wardrobe/plugin/Cargo.lock",
                 "cargo":TOOL/"bin/cargo.exe", "msvc_std":SYSROOT/"lib", "cargo_home":LAB/"mod-cargo",
                 "clang":LAB/"qa/gpu/llvm/bin/x86_64-w64-mingw32-clang.exe"}
        for key, path in items.items():
            print("OK" if path and Path(path).exists() else "MISSING",key,path)
        return
    if args.mode == "verify":
        print(json.dumps(audit(base,args.models.resolve()),indent=2))
        return
    src, out = args.source.resolve(strict=True), args.out.resolve()
    check(src.is_file() and src.suffix.lower() in (".blend",".vrm",".glb",".gltf",".fbx",".obj"), "extract supported model first")
    check(not out.is_relative_to(base) and not out.exists(), "choose a fresh directory outside the payload")
    opts = json.loads(args.settings.read_text("utf-8-sig")) if getattr(args,"settings",None) else {}
    fields = {"objects","bones","textures","triangles","fold","rigid","repeat"}
    if args.mode == "classic":
        fields.update(("normals", "specular"))
    check(isinstance(opts,dict) and not set(opts)-fields, "unknown settings")
    if args.mode != "inspect":
        check(shutil.which("node") and args.meshopt.is_file(), "missing Node or local meshoptimizer")
    if args.mode == "prepare":
        check((base/"Source/Wardrobe/plugin/Cargo.lock").is_file(), "missing 313 source tree")
    if args.mode == "classic":
        from classic import reference, export
        rigs = reference(args.rig.resolve(strict=True))
    work = out/"work"
    cmd = extraction_command(args.blender, args.bpy_python, src, work,
                             "inspect" if args.mode == "inspect" else "prepare")
    out.mkdir(parents=True)
    work.mkdir()
    save(work/"settings.json",opts)
    env = {k:v for k,v in os.environ.items() if not k.startswith(("PYTHONPATH","BLENDER_USER_SCRIPTS"))}
    with (out/"blender.log").open("xb") as log:
        process = subprocess.run(cmd,cwd=work,env=env,stdout=log,stderr=subprocess.STDOUT,
                                 creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    log = (out/"blender.log").read_text("utf8",errors="replace")
    check(process.returncode == 0 and "AVATAR_EXTRACT_OK" in log, f"see {out/'blender.log'}\n"+log[-1200:])
    report = json.loads((work/"inventory.json").read_text("utf8"))
    visible = [x for x in report["objects"] if x["visible"] and x["render"]]
    print("Blender", report["blender"], report["importer"])
    print("Inventory",work/"inventory.json","rigs",len(report["rigs"]),"visible",len(visible),
          "triangles",sum(x["triangles"] for x in visible),"images",len(report["images"]))
    if args.mode == "inspect":
        save(out/"settings.example.json",dict(objects=[x["name"] for x in visible if x["triangles"]],
                                              bones={},fold={},rigid={},textures={},repeat=[],triangles=[96000,13500,7600]))
        return
    if args.mode == "classic":
        report = export(rigs, work, opts, args.meshopt)
        save(out/"report.json", dict(source=src.name, source_sha256=sha(src),
                                     rig_sha256=sha(args.rig), **report))
        print("Classic assets only:", out, "reader lengths:", report["assets"]["lengths"])
        return
    from retarget import prepare
    dest = out/"Models"
    dest.mkdir()
    info = prepare(base,work,dest,opts,args.meshopt)
    result = audit(base,dest,dest/"Classic290.pack")
    stage(base,out/"Wardrobe",result["lengths"])
    save(out/"report.json",dict(source=src.name,source_sha256=sha(src),mapping=info,assets=result,
         preview_only=True, notes=["static skin preview; no dedicated hair, face, hem or elbow tables",
         "flat normal and default specular maps; check alpha, proportions and skinning visually",
         "requires new paired runtime and integrity manifests before use"]))
    print("Preview",out,"LOD vertices",[x["vertices"] for x in result["lods"]],
          "anchors",len(info["anchors"]),"folded",len(info["folded"]))
    print("Review report.json. No executable game was created or started.")
    if args.build:
        subprocess.run([sys.executable,"-B",HERE/"build_guest.py",out,"--base",base],check=True)


if __name__ == "__main__":
    try:
        main()
    except (OSError,ValueError,KeyError,IndexError,TypeError,subprocess.CalledProcessError) as exc:
        sys.exit(f"STOP: {exc}")
