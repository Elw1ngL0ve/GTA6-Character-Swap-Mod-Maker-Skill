"""Control an opted-in Blender Avatar Studio window using local JSON messages."""
import argparse
import json
import os
from pathlib import Path
import sys
import time
import uuid

ROOT = Path(os.getenv("LOCALAPPDATA") or (Path.home() / ".cache")) / "GTA6Avatar" / "blender"


def sessions():
    for file in ROOT.glob("*/session.json"):
        try:
            if time.time() - file.stat().st_mtime < 12:
                data = json.loads(file.read_text("utf8"))
                if data["id"] == file.parent.name and data.get("protocol") == 1:
                    yield data
        except (ValueError, KeyError, OSError):
            continue


def request(payload, session=None, timeout=12):
    choices = [s for s in sessions() if not session or s["id"] == session]
    if not choices:
        raise ValueError("没有在线窗口。在 Blender 的 N 侧栏 → GTA6 → 允许 AI 控制。")
    if len(choices) > 1:
        raise ValueError("多个窗口在线。先运行 sessions，再用 --session ID 指定一个窗口。")
    folder = ROOT / choices[0]["id"]
    uid = uuid.uuid4().hex
    pending = folder / (uid + ".ask")
    answer = folder / (uid + ".reply")
    body = json.dumps({"request":payload, "expires":time.time()+timeout},
                      ensure_ascii=False, allow_nan=False).encode("utf8")
    if len(body) > 1048576:
        raise ValueError("单次命令不能超过 1 MiB")
    temp = folder / (uid + ".tmp")
    temp.write_bytes(body)
    temp.replace(pending)
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if answer.exists():
            data = json.loads(answer.read_text("utf8"))
            answer.unlink(missing_ok=True)
            if not data["ok"]:
                raise ValueError(data["error"])
            return data["result"]
        time.sleep(.05)
    try:
        pending.unlink()
        raise TimeoutError("命令未被取走，已取消。")
    except FileNotFoundError:
        raise TimeoutError("Blender 已接收，结果未返回。先读取 scene 或 bones，避免重复写入。")


def command():
    from open_studio import add_options, launch

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", help="ID from sessions (required for multiple active windows)")
    parser.add_argument("--timeout", type=float, default=12)
    sub = parser.add_subparsers(dest="op", required=True)
    for name in ("sessions", "scene", "play", "pause", "restore", "keep"):
        sub.add_parser(name)
    p = sub.add_parser("open", help="start a separate Blender studio window")
    p.add_argument("--blender", type=Path, help="Blender executable or auto (default)")
    add_options(p)
    p = sub.add_parser("load")
    p.add_argument("path", type=Path, help="local GLB, glTF or FBX file")
    p.add_argument("--rest-fit",type=Path,help="matching Classic HD rest table")
    sub.add_parser("frame").add_argument("frame", type=int)
    sub.add_parser("select").add_argument("object")
    view = sub.add_parser("view")
    view.add_argument("direction", choices=("front","back","left","right","three","current"))
    view.add_argument("--object")
    view.add_argument("--bones", choices=("on","off"))
    for name in ("transform","pose"):
        p = sub.add_parser(name)
        p.add_argument("bone" if name == "pose" else "object")
        if name == "pose":
            p.add_argument("--rig")
        p.add_argument("--rot", type=float, nargs=3, metavar=("X","Y","Z"), help="local XYZ degrees")
        p.add_argument("--loc", type=float, nargs=3, metavar=("X","Y","Z"))
        p.add_argument("--scale", type=float, nargs=3, metavar=("X","Y","Z"))
        p.add_argument("--key", type=int, help="frame for a keyframe")
    p = sub.add_parser("bones")
    p.add_argument("--rig")
    p.add_argument("--match", help="bone name contains")
    p = sub.add_parser("morph")
    p.add_argument("object")
    p.add_argument("shape")
    p.add_argument("value", type=float)
    p.add_argument("--key", type=int)
    p = sub.add_parser("motion")
    p.add_argument("name", choices=("idle","walk","run","wave","squat"))
    p.add_argument("--rig")
    p.add_argument("--strength", type=float, help="0.1 to 1.5")
    p.add_argument("--frames", type=int, help="loop duration in frames")
    p.add_argument("--paused", action="store_true")
    p = sub.add_parser("send", help="send a JSON command, including a keyframe clip")
    p.add_argument("file", help="UTF-8 file, or - for standard input")
    a = vars(parser.parse_args())
    session = a.pop("session")
    timeout = a.pop("timeout")
    if not .5 <= timeout <= 180:
        raise ValueError("timeout must be between .5 and 180 seconds")
    if a["op"] == "sessions":
        return list(sessions())
    if a["op"] == "open":
        if session:
            raise ValueError("open starts a new window. Use load for an existing session.")
        a.pop("op")
        return launch(**a)
    if a["op"] == "send":
        raw = sys.stdin.buffer.read() if a["file"] == "-" else Path(a["file"]).read_bytes()
        a = json.loads(raw.decode("utf-8-sig"))
    if a.get("op") == "load":
        a["path"] = str(Path(a["path"]).resolve(strict=True))
        if a.get("rest_fit"):
            a["rest_fit"] = str(Path(a["rest_fit"]).resolve(strict=True))
    return request({k:v for k,v in a.items() if v is not None}, session, timeout)


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf8")
    try:
        print(json.dumps(command(), indent=2, ensure_ascii=False))
    except (ValueError, KeyError, OSError, TypeError, AttributeError) as exc:
        sys.exit(f"ERROR: {exc}")
