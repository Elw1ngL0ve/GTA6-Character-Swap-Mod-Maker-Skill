"""Draft a per-model mapping file. Suggestions are for review, never applied in place."""
import argparse
from pathlib import Path
import json
import numpy as np
from build_guest import BASE
from native import check, template
from retarget import rig_map


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("preview",type=Path)
    p.add_argument("--base",type=Path,default=BASE)
    opt = p.parse_args()
    work = opt.preview/"work"
    scene = json.loads((work/"scene.json").read_text("utf8"))
    cfg = json.loads((work/"settings.json").read_text("utf8"))
    ref, bind = template(opt.base,0)
    names = [b["name"] for b in ref["nodes"][:53]]
    bones = scene["bones"]
    mapping, direct, _, _, _, info = rig_map(bones,names,-bind[:,3,:3],cfg.get("bones",{}),cfg.get("fold",{}))
    anchors = {b["name"]:np.array(b["head"]) for b in bones}
    target = [k for k in names[:23] if k in info["anchors"]]
    landmarks = np.array([anchors[info["anchors"][k]] for k in target])
    hints = {}
    for o in scene["objects"]:
        with np.load(work/o["file"],allow_pickle=False) as f:
            ids, joints, weights = f["influences"].T
            positions = f["p"]
        for k in np.unique(joints).astype(int):
            if k in direct:
                continue
            mask = joints == k
            center = np.average(positions[ids[mask].astype(int)],weights=weights[mask],axis=0)
            nearest = np.argsort(np.linalg.norm(landmarks-center,axis=1))[:3]
            hints.setdefault(bones[k]["name"],[]).append(dict(mesh=o["name"],vertices=int(mask.sum()),
                 inherited=names[mapping[k]] if mapping[k]>=0 else None,nearest=[target[j] for j in nearest]))
    cfg.setdefault("fold",{})
    cfg.setdefault("textures",{})
    for name, group in hints.items():
        if not group[0]["inherited"]:
            cfg["fold"][name] = max(group,key=lambda entry:entry["vertices"])["nearest"][0]
    for m in scene["materials"]:
        if "issue" in m:
            cfg["textures"][m["name"]] = ""
    files = [opt.preview/"weights.review.json",opt.preview/"settings.review.json"]
    check(not any(x.exists() for x in files),"review already exists")
    for path, data in zip(files,[dict(anchors=info["anchors"],hints=hints,materials=scene["materials"]),cfg]):
        with path.open("x",encoding="utf8") as f:
            json.dump(data,f,ensure_ascii=False,indent=2)
    print("Draft only. Review",len(hints),"secondary bones and",len(scene["materials"]),"materials in",opt.preview)


if __name__ == "__main__":
    main()

