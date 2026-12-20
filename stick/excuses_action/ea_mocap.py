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
