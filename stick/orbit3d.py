"""3D posing + an orbiting camera for the mocap stick figures.

pose3(name, t, pos, heading): our skeleton (SEG lengths) built from the capture's 3D joint directions, hip locked at
pos (x, z on the ground plane, y up), facing `heading` (radians, 0 = +x). Cam(yaw, pitch, zoom, cx, floor_y) projects
world points to the 1x screen; figure() then draws them like any other pose.
"""
import math

import numpy as np

from mocap import SEG
from tryagain2 import clip

KEYS = ("hip", "neck", "head", "el", "hl", "er", "hr", "kl", "fl", "kr", "fr")


def pose3(name, t, pos=(0.0, 0.0), heading=0.0, scale=1.0):
    c = clip(name)
    f = c.frame(t)
    i = int(f)
    a = f - i
    J = {k: c.J[k][i] * (1 - a) + c.J[k][i + 1] * a for k in c.J}
    ax0, ax1 = c.ax

    def loc(v):   # mocap vector -> (forward, up, lateral)
        return np.array([v[0] * ax0 + v[2] * ax1, v[1], -v[0] * ax1 + v[2] * ax0])

    def d(a_, b_):
        v = loc(J[b_] - J[a_])
        n = np.linalg.norm(v)
        return v / n if n > 1e-6 else np.array([0.0, 1.0, 0.0])
    k = c.px * scale
    hip = np.array([0.0, (J["hip"][1] - c.ground) * k, 0.0])
    P = {"hip": hip}
    P["neck"] = hip + d("hip", "neck") * SEG["neck"] * scale
    P["head"] = P["neck"] + d("neck", "headtop") * SEG["head"] * scale
    for s in "lr":
        P["e" + s] = P["neck"] + d("sh" + s, "e" + s) * SEG["el"] * scale
        P["h" + s] = P["e" + s] + d("e" + s, "h" + s) * SEG["hl"] * scale
        P["k" + s] = hip + d("hip" + s, "k" + s) * SEG["kl"] * scale
        P["f" + s] = P["k" + s] + d("k" + s, "f" + s) * SEG["fl"] * scale
    raw_low = min(J["fl"][1], J["fr"][1]) - c.ground
    dy = raw_low * k - min(P["fl"][1], P["fr"][1])
    ch, sh = math.cos(heading), math.sin(heading)
    out = {}
    for kk, v in P.items():
        fwd, up, lat = v[0], v[1] + dy, v[2]
        out[kk] = np.array([pos[0] + fwd * ch - lat * sh, up, pos[1] + fwd * sh + lat * ch])
    return out


def blend3(a, b, k):
    return {j: a[j] * (1 - k) + b[j] * k for j in a}


def shift3(p, dx=0.0, dy=0.0, dz=0.0, keys=None):
    v = np.array([dx, dy, dz])
    return {j: (q + v if (keys is None or j in keys) else q) for j, q in p.items()}


def to_floor(p, k, margin=9.0):
    """drop/raise the body so its lowest joint lies on the floor (k = how much)"""
    low = min(q[1] for q in p.values()) - margin
    return shift3(p, dy=-low * k)


class Cam:
    def __init__(self, yaw, pitch, zoom, cx, cy_screen, W):
        self.yaw, self.pitch, self.z, self.cx, self.fy, self.W = yaw, pitch, zoom, cx, cy_screen, W
        self.c, self.s = math.cos(yaw), math.sin(yaw)
        self.cp, self.sp = math.cos(pitch), math.sin(pitch)

    def depth(self, v):
        return -v[0] * self.s + v[2] * self.c

    def pt(self, v):
        xr = v[0] * self.c + v[2] * self.s
        dep = -v[0] * self.s + v[2] * self.c
        y = v[1] * self.cp + dep * self.sp
        return (self.W / 2 + (xr - self.cx) * self.z, self.fy - y * self.z)

    def pose(self, p):
        return {j: self.pt(q) for j, q in p.items()}

    def facing(self, heading):
        return 1 if math.cos(heading - self.yaw) >= 0 else -1


class PCam:
    """a real (pinhole) camera: position orbiting `target` at yaw / pitch / dist; f = focal length in px"""

    def __init__(self, target, yaw, pitch, dist, f, W, H, cy=0.5):
        tx, ty, tz = target
        self.C = np.array([tx - dist * math.sin(yaw) * math.cos(pitch), ty + dist * math.sin(pitch),
                           tz - dist * math.cos(yaw) * math.cos(pitch)])
        fw = np.array(target, float) - self.C
        self.fw = fw / np.linalg.norm(fw)
        r = np.cross(self.fw, np.array([0.0, 1.0, 0.0]))
        self.r = r / np.linalg.norm(r)
        self.u = np.cross(self.r, self.fw)
        self.f, self.W, self.H, self.cy = f, W, H, cy
        self.yaw = yaw

    def depth(self, v):
        return float(np.dot(np.asarray(v, float) - self.C, self.fw))

    def scale_at(self, v):
        return self.f / max(1.0, self.depth(v))

    def pt(self, v):
        d = np.asarray(v, float) - self.C
        zc = max(1.0, float(np.dot(d, self.fw)))
        return (self.W / 2 - self.f * float(np.dot(d, self.r)) / zc, self.H * self.cy - self.f * float(np.dot(d, self.u)) / zc)

    def pose(self, p):
        return {j: self.pt(q) for j, q in p.items()}

    def facing(self, heading):
        fwd = np.array([math.cos(heading), 0.0, math.sin(heading)])
        return 1 if -float(np.dot(fwd, self.r)) >= 0 else -1
