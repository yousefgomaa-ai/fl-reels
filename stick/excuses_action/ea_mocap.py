"""Real CMU motion capture for the cairo rig (ea.draw_char).  mocap_pose() takes a BVH clip, retargets it to our skeleton from the side
(stick/mocap.py) and returns a pose dict the rig can draw: pelvis, feet, hands (arms 'given'), lean.  Always faces right; flip while drawing.
"""
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import mocap  # noqa

D = mocap.CMU + "/"
_C = {}
SC = 0.708                      # mocap leg (113 px) -> rig leg (80 px)


def clip(name):
    if name not in _C:
        d, n = name.split("/") if "/" in name else (name.split("_")[0].zfill(3), name)
        path = D + (name if "/" in name else d + "/" + n) + ".bvh"
        if not os.path.exists(path):
            os.makedirs(os.path.dirname(path), exist_ok=True)
            os.system(f"git -C {os.path.dirname(D.rstrip('/'))} show HEAD:data/{d}/{n}.bvh > {path}")
        _C[name] = mocap.load(path)
    return _C[name]


def info(name):
    c = clip(name)
    return c.dur


def stride_px(name, t0, t1):
    """how far the hips travel (rig pixels) between two clip times: for distance-driven walking"""
    c = clip(name)
    a = c._2d("hip", c.frame(t0))
    b = c._2d("hip", c.frame(t1))
    return abs(b[0] - a[0]) * c.px * SC


def mocap_pose(name, t, x=0.0, floor=0.0, loop=None, lock=True, rate=1.0):
    """t = seconds into the clip (or into the loop range loop=(a, b))
    lock=True keeps the pelvis at x (in place); lock=False lets the capture's own travel run from x"""
    c = clip(name)
    if loop is not None:
        a, b = loop
        tt = a + ((t * rate) % (b - a))
    else:
        tt = t * rate
    P = c.pts(tt, x0=x, floor=floor, scale=SC, facing=1, loop=False, x_lock=(x if lock else None))
    hip, neck = np.array(P["hip"]), np.array(P["neck"])
    d = neck - hip
    lean = math.atan2(d[0], -d[1])
    sh = (hip[0] + math.sin(lean) * 50, hip[1] - math.cos(lean) * 50)
    nk = neck

    def hand(k):
        h = np.array(P[k])
        return (sh[0] + (h[0] - nk[0]), sh[1] + (h[1] - nk[1]))
    fl, fr = P["fl"], P["fr"]
    p = dict(pelvis=(hip[0], hip[1]), fL=fl, fR=fr, plL=fl[1] > floor - 7.0, plR=fr[1] > floor - 7.0, lean=lean, swing=0.0, c=0.0, kind="stand",
             arms="given", hN=hand("hr"), hF=hand("hl"), slump=0.0, breath=math.sin(tt * 6.0))
    return p


def shift_pose(p, dx=0.0, dy=0.0):
    q = dict(p)
    for k in ("pelvis", "fL", "fR", "hN", "hF"):
        if k in q:
            q[k] = (q[k][0] + dx, q[k][1] + dy)
    return q


def mocap_view(name, t, x=0.0, floor=0.0, yaw=0.95, loop=None, rate=1.0, mirror=False):
    """a 3/4 view of the capture: yaw 0 = side view, ~pi/2 = looking straight at the front.  The body stays in place at x (pelvis).
    Returns a pose with explicit knees (kL, kR) and elbows (eN, eF) so the rig draws exactly the projected joints."""
    c = clip(name)
    if loop is not None:
        a, b = loop
        tt = a + ((t * rate) % (b - a))
    else:
        tt = t * rate
    f = c.frame(tt)
    i = int(f)
    al = f - i
    J = {k: c.J[k][i] * (1 - al) + c.J[k][i + 1] * al for k in c.J}
    ax = c.ax
    perp = np.array([-ax[1], ax[0]])
    a_dir = math.cos(yaw) * ax + math.sin(yaw) * perp
    d_dir = -math.sin(yaw) * ax + math.cos(yaw) * perp

    def sx(v):
        return v[0] * a_dir[0] + v[2] * a_dir[1]

    def dep(v):
        return v[0] * d_dir[0] + v[2] * d_dir[1]
    k = c.px * SC
    sgn = -1.0 if mirror else 1.0
    hipv = J["hip"]
    hip = np.array([x, floor - (hipv[1] - c.ground) * k])

    def chain(frm, to, length):
        v = J[to] - J[frm]
        n = np.linalg.norm(v) or 1.0
        u = v / n
        return np.array([sgn * (u[0] * a_dir[0] + u[2] * a_dir[1]), -u[1]]) * length * SC

    neck = hip + chain("hip", "neck", mocap.SEG["neck"])
    head = neck + chain("neck", "headtop", mocap.SEG["head"])
    out = {}
    for side in "lr":
        e = neck + chain("sh" + side, "e" + side, mocap.SEG["el"])
        h = e + chain("e" + side, "h" + side, mocap.SEG["hl"])
        kn = hip + chain("hip" + side, "k" + side, mocap.SEG["kl"])
        ft = kn + chain("k" + side, "f" + side, mocap.SEG["fl"])
        out[side] = (e, h, kn, ft)
    # keep the lowest foot on the floor
    low = max(out["l"][3][1], out["r"][3][1])
    dy = floor - low
    # depth of the figure's forward direction: > 0 = he is facing us
    fwd_dep = float(np.dot(np.array([ax[0], ax[1]]), d_dir))
    d = neck - hip
    lean = math.atan2(d[0], -d[1])
    sh_rig = (hip[0] + math.sin(lean) * 50, hip[1] - math.cos(lean) * 50 + dy)
    hipp = (hip[0], hip[1] + dy)

    def rel_sh(pt):
        return (sh_rig[0] + (pt[0] - neck[0]), sh_rig[1] + (pt[1] - neck[1]))

    def rel_hip(pt):
        return (hipp[0] + (pt[0] - hip[0]), hipp[1] + (pt[1] - hip[1]))
    (el, hl, kl, fl), (er, hr, kr, fr) = out["l"], out["r"]
    p = dict(pelvis=hipp, fL=(fl[0], fl[1] + dy), fR=(fr[0], fr[1] + dy), kL=rel_hip(kl), kR=rel_hip(kr), plL=fl[1] + dy > floor - 7.0, plR=fr[1] + dy > floor - 7.0,
             lean=lean, swing=0.0, c=0.0, kind="stand", arms="given", eN=rel_sh(er), hN=rel_sh(hr), eF=rel_sh(el), hF=rel_sh(hl), slump=0.0,
             breath=math.sin(tt * 6.0), facing_cam=fwd_dep)
    return p
