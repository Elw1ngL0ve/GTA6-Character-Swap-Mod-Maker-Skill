"""Scene-only adaptation of a user-supplied Classic HD rig. No game files are changed."""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
from tempfile import TemporaryDirectory
import numpy as np

# The optional rest data is indexed against this exact input mesh.
HD = "626659e615f51e8de50fb64013a2d821c9494179e285a76309870ab89a6bc0d5"


def ramp(v):
    t = np.clip(v,0.,1.)
    return t*t*(3.-2.*t)


def blend_elbows(pos, joints, weights, heads):
    # Approximate a smooth hinge only on the two existing arm groups. Preserve
    # their combined influence and leave fingers, wrists and torso weights intact.
    for upper in (8,16):
        lower = upper+1
        shoulder, elbow, wrist = heads[upper:upper+3]
        a,b = elbow-shoulder, wrist-elbow
        a /= np.linalg.norm(a)
        b /= np.linalg.norm(b)
        axis = (a+b)/np.linalg.norm(a+b)
        p = pos-elbow
        along = p@axis
        radial = np.linalg.norm(p-along[:,None]*axis,axis=1)
        total = np.where((joints==upper)|(joints==lower),weights,0.).sum(1)
        affected = np.flatnonzero((total>.92)&(abs(along)<.116)&(radial<.105))
        # Wider inside blend at the fold; rigid panels above the elbow move with the upper arm.
        ratio = ramp((along[affected]+.058)/.131)
        fade = ramp((.116-abs(along[affected]))/.042)
        for row,i in enumerate(affected):
            current = weights[i,joints[i]==lower].sum()/total[i]
            part = float(current + (ratio[row]-current)*fade[row])
            other = [(int(g),float(w)) for g,w in zip(joints[i],weights[i])
                     if w>1e-6 and g!=upper and g!=lower]
            if len(other)>2:
                continue
            values = [(upper,total[i]*(1-part)),(lower,total[i]*part)]+other
            values += [(0,0.)]*(4-len(values))
            joints[i],weights[i] = zip(*sorted(values,key=lambda x:-x[1]))


@contextmanager
def prepared(path, table=None):
    if path.stat().st_size != 5783340:
        if table:
            raise ValueError("该修形表需要匹配的 Classic 高清模型")
        yield path,False
        return
    data = bytearray(path.read_bytes())
    if hashlib.sha256(data).hexdigest() != HD:
        if table:
            raise ValueError("模型与高清修形表不匹配，未应用")
        yield path,False
        return
    n = struct.unpack_from("<I",data,12)[0]
    doc = json.loads(data[20:20+n])
    attrs = doc["meshes"][0]["primitives"][0]["attributes"]

    def array(idx, fmt, dim):
        item = doc["accessors"][idx]
        view = doc["bufferViews"][item["bufferView"]]
        start = 28+n+view.get("byteOffset",0)+item.get("byteOffset",0)
        return np.frombuffer(data,dtype=fmt,count=item["count"]*dim,offset=start).reshape(-1,dim)

    p = array(attrs["POSITION"],"<f4",3)
    normals = array(attrs["NORMAL"],"<f4",3)
    if table:
        raw = Path(table).read_bytes()
        if len(raw)%28 or not raw:
            raise ValueError("修形数据格式错误")
        delta = np.frombuffer(raw, dtype=[("id","<u4"),("p","<3f"),("n","<3f")])
        ids = delta["id"]
        if (np.any(ids>=len(p)) or np.any(ids[1:]<=ids[:-1]) or
                not np.isfinite(delta["p"]).all() or not np.isfinite(delta["n"]).all() or
                np.any(abs(delta["p"]-p[ids])>.052)):
            raise ValueError("修形数据超出本模型的允许范围")
        p[ids] = delta["p"]
        normals[ids] = delta["n"]
    bind = array(doc["skins"][0]["inverseBindMatrices"],"<f4",16)
    blend_elbows(p,array(attrs["JOINTS_0"],"u1",4),array(attrs["WEIGHTS_0"],"<f4",4),-bind[:,12:15])
    with TemporaryDirectory(prefix="avatar-preview-") as tmp:
        ready = Path(tmp)/path.name
        ready.write_bytes(data)
        texture = path.with_name("Tifa.png")
        if texture.is_file():
            try:
                os.link(texture,ready.parent/texture.name)
            except OSError:
                shutil.copyfile(texture,ready.parent/texture.name)
        yield ready,True
