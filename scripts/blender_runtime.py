"""Find Blender without starting it. Shared by the studio and offline exporters."""
import os
from pathlib import Path
import re
import shutil
import sys


def installed():
    """Yield conventional installations, newest numbered Windows directory first."""
    if sys.platform == "win32":
        roots = [Path(os.environ[k]) for k in ("ProgramW6432", "ProgramFiles") if os.getenv(k)]
        if os.getenv("LOCALAPPDATA"):
            roots.append(Path(os.environ["LOCALAPPDATA"]) / "Programs")
        candidates = []
        for root in dict.fromkeys(roots):
            for path in (root / "Blender Foundation").glob("Blender */blender.exe"):
                match = re.fullmatch(r"Blender (\d+)\.(\d+)(?:\.(\d+))?(?: LTS)?", path.parent.name, re.I)
                if match:
                    version = tuple(map(int, match.groups("0")))
                    if version >= (4, 5, 0):
                        candidates.append((version, path))
        for _, path in sorted(candidates, key=lambda pair: pair[0], reverse=True):
            yield path
        if os.getenv("ProgramFiles(x86)"):
            yield Path(os.environ["ProgramFiles(x86)"]) / "Steam/steamapps/common/Blender/blender.exe"
    elif sys.platform == "darwin":
        for root in (Path("/Applications"), Path.home() / "Applications"):
            yield root / "Blender.app/Contents/MacOS/Blender"
    else:
        yield Path("/snap/bin/blender")


def resolve_blender(value=None, *, fallback=None):
    """Keep a user-selected binary authoritative, including when its path is stale."""
    explicit = os.fspath(value) if value is not None else "auto"
    if explicit == "auto":
        explicit = os.getenv("BLENDER")
    if explicit and explicit != "auto":
        path = Path(explicit).expanduser()
        if not path.is_file():
            raise ValueError(f"Blender executable not found: {path} (check --blender or BLENDER)")
        return path.absolute()
    name = "blender.exe" if os.name == "nt" else "blender"
    on_path = shutil.which(name)
    if on_path:
        return Path(on_path).absolute()
    for path in installed():
        if path.is_file():
            return path
    # A portable install can live on a different drive. This file stays out of Git.
    pointer = Path(__file__).resolve().parents[1] / "local/blender.txt"
    if pointer.is_file():
        portable = Path(pointer.read_text("utf-8-sig").strip()).expanduser()
        if not portable.is_absolute() or not portable.is_file():
            raise ValueError(f"Set an absolute Blender executable path in {pointer} or use --blender PATH")
        return portable
    if fallback and fallback.is_file():
        return fallback.absolute()
    raise ValueError("Blender not found. Use --blender PATH or set BLENDER to a Blender 4.5 LTS / 5.x executable.")
