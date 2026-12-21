"""Humanoid motion studies. All calculations use armature space and real segment lengths."""
from math import sin, cos, pi, sqrt, atan2
import re
from mathutils import Vector, Quaternion

MOTIONS = (("idle", "呼吸待机", 3.2), ("walk", "原地行走", 1.1),
           ("run", "跑步", .76), ("wave", "挥手", 2.6), ("squat", "下蹲", 2.8))


def norm(name):
    text = name.rsplit(":", 1)[-1].lower()
    return re.sub("[^a-z0-9]", "", re.sub(r"^(?:def-|mixamorig\d*|skel_|j_bip_|bip0*1[ _])", "", text))


def humanoid(rig):
    """Use deform landmarks. Keep unmatched rig controls available to direct commands."""
    lookup = {}
    for b in rig.data.bones:
        key = norm(b.name)
        if key not in lookup or b.use_deform:
            lookup[key] = b
    result = {}
    def pick(label, names):
        for name in names:
            if name in lookup:
                result[label] = lookup[name]
                break
    pick("root", ("hips","pelvis","hip","chips"))
    pick("chest", ("spine4","spine04","upperchest","cupperchest","chest","cchest",
                   "spine3","spine03","spine2","spine02","spine1","spine"))
    pick("head", ("head","chead"))
    for side, word in (("L","left"),("R","right")):
        for key, aliases in (("thigh",("thigh","upleg","upperleg")),
                             ("shin",("calf","shin","leg","lowerleg")),
                             ("foot",("foot","ankle")),("arm",("upperarm","arm")),
                             ("elbow",("forearm","lowerarm","elbow")),("hand",("hand","wrist"))):
            pick(side+key, [v for alias in aliases for v in
                            (word+alias, side.lower()+alias, alias+side.lower(), alias+word)])
    return result


def solve_leg(top, target, pole, a, b):
    axis = target-top
    d = min(a+b-1e-5, max(abs(a-b)+1e-5, axis.length))
    axis.normalize()
    across = pole - axis*pole.dot(axis)
    if across.length < 1e-6:
        raise ValueError("腿部参考方向异常，请确认静置骨架")
    across.normalize()
    reach = (a*a - b*b + d*d)/(2*d)
    knee = top + axis*reach + across*sqrt(max(0., a*a-reach*reach))
    return knee-top, top + axis*d - knee


def arm_rotation(chest, humerus, radius, upper, lower):
    # Align the plane of flexion, not just two independent segments. In a
    # straight T-pose the bind elbow has no pole, so retain the existing roll.
    q = (chest @ humerus).rotation_difference(upper) @ chest
    bend = humerus.normalized().cross(radius.normalized())
    desired = upper.normalized().cross(lower.normalized())
    if bend.length > .12 and desired.length > .08:
        u = upper.normalized()
        first = (q @ bend).normalized()
        last = desired.normalized()
        twist = atan2(u.dot(first.cross(last)), first.dot(last))
        q = Quaternion(u, max(-.52, min(.52,twist))*.78) @ q
    return q,(q @ radius).rotation_difference(lower) @ q


def samples(rig, name, frames, gain):
    """Yield local basis rotations and offsets, independent of Blender's bone roll."""
    b = humanoid(rig)
    required = ["root","chest","head"]+[s+k for s in "LR" for k in ("thigh","shin","foot","arm","elbow","hand")]
    missing = [k for k in required if k not in b]
    if missing:
        raise ValueError("预设需要完整人形骨架，未匹配 " + ", ".join(missing) + "。可按实际骨名用 pose 或 clip。")
    p = {k:bone.head_local.copy() for k,bone in b.items()}
    root = p["root"]
    up = (p["head"]-root).normalized()
    side = (p["Lthigh"]-p["Rthigh"]).normalized()
    fwd = side.cross(up).normalized()
    up = fwd.cross(side).normalized()
    if up.length < .9:
        raise ValueError("骨盆和头部方向不可用")
    lengths = {}
    for s in "LR":
        for k,child in (("thigh","shin"),("shin","foot"),("arm","elbow"),("elbow","hand")):
            lengths[s+k] = (p[s+child]-p[s+k]).length
    if min(lengths.values()) < 1e-4:
        raise ValueError("肢段长度过小，请检查源骨架")
    height = (sum(lengths[s+k] for s in "LR" for k in ("thigh","shin"))/2)
    rest = {k:bone.matrix_local.to_quaternion() for k,bone in b.items()}
    ident = Quaternion()
    travelling = name in ("walk","run")
    fast = name == "run"
    steps = min(frames, 48)
    previous = {}
    for i in range(steps+1):
        offset = round(i*frames/steps)
        t = offset/frames
        phase = t*2*pi
        c, w = cos(phase),sin(phase)
        squat = (1-c)*.5*min(gain,1.25) if name=="squat" else 0.
        arms_up = min(1., t*5, (1.-t)*5)
        wave = arms_up**2*(3.-2.*arms_up)*min(gain,1.1) if name=="wave" else 0.
        stride = (.31 if fast else .235)*gain if travelling else 0.
        tilt = (.18 if fast else .042)*gain if travelling else 0.
        shift = side*(.034*w*gain if travelling else .012*w*gain)
        shift -= fwd*(.235*squat)
        shift += up*(-.355*squat-.009*(1-c)*gain)
        if travelling:
            shift -= up*((.115 if fast else .047)*gain**1.5*(.54+.46*c*c))
        shift *= height
        pelvis = Quaternion(up, -.10*c*gain if travelling else 0.)
        chest = Quaternion(up, .14*c*gain if travelling else .035*w*gain)
        chest @= Quaternion(side, tilt+.53*squat+.018*w*gain)
        world = {"root":pelvis, "chest":chest, "head":Quaternion(side, tilt*.34+.14*squat)}
        for s,sign in (("L",1),("R",-1)):
            a,e,h = s+"arm",s+"elbow",s+"hand"
            thigh,shin,foot = s+"thigh",s+"shin",s+"foot"
            # Each foot moves backwards during support. It only lifts on the return.
            u = (t + (0 if sign==1 else .5)) % 1.
            in_air = u >= .5
            along = (1.-4.*u) if not in_air else -cos((u-.5)*2*pi)
            lift = max(0.,-sin(phase)*sign)**1.5
            ankle = p[foot] + fwd*(stride*height*along)
            if travelling:
                ankle += up*height*lift*(.215 if fast else .092)*gain
            hip = root + shift + pelvis @ (p[thigh]-root)
            v1,v2 = solve_leg(hip, ankle, fwd+side*(.09*sign),lengths[thigh],lengths[shin])
            world[thigh] = (p[shin]-p[thigh]).rotation_difference(v1)
            world[shin] = (world[thigh] @ (p[foot]-p[shin])).rotation_difference(v2) @ world[thigh]
            world[foot] = Quaternion(side, -.33*lift*gain if travelling else 0.)
            swing = (-sign*c*(.59 if fast else .32) if travelling else .032*w)*gain
            swing -= .18 if fast else .085
            upper = (-up*cos(swing) + fwd*sin(swing) + side*sign*.195).normalized()
            bend = swing+(1.12 if fast else .32+.055*sin(swing) if travelling else .2)
            lower = (-up*cos(bend) + fwd*sin(bend) + side*sign*.026).normalized()
            if squat:
                upper = upper.lerp(fwd-up*.23+side*sign*.14, min(1.,squat))
                lower = lower.lerp(fwd+up*.16-side*sign*.1, min(1.,squat))
            if sign == -1 and wave:
                upper = upper.lerp(-side*.87+fwd*.45-up*.22, wave)
                # Bend through the front of the body, then sweep above the elbow.
                lower = lower.lerp(up+fwd*.12 + side*(.38*sin(phase*3)),wave)
                lower += fwd*(1.35*wave*(1.-wave))
            world[a],world[e] = arm_rotation(chest,p[e]-p[a],p[h]-p[e],upper,lower)
            middle = rig.data.bones.get("SKEL_"+s+"_Finger21")
            if middle and middle.parent == b[h]:
                palm = world[e] @ (middle.head_local-p[h])
                actual = palm.rotation_difference(lower)
                world[h] = Quaternion().slerp(actual,.56) @ world[e]
            if sign == -1 and wave:
                world[h] = Quaternion(fwd, .26*wave*sin(phase*3+.25)) @ world[e]
        rotations = {b[k].name:q for k,q in world.items()}
        pose = {}
        for key,q in world.items():
            bone = b[key]
            parent = bone.parent
            while parent and parent.name not in rotations:
                parent = parent.parent
            inherited = rotations[parent.name] if parent else ident
            local = rest[key].inverted() @ inherited.inverted() @ q @ rest[key]
            local.normalize()
            if key in previous and previous[key].dot(local) < 0:
                local.negate()
            previous[key] = local
            values = {"quat":local}
            if key == "root":
                values["loc"] = rest[key].inverted() @ shift
            pose[bone.name] = values
        yield 1+offset, pose
