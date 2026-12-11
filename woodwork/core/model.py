"""The data a builder returns: boards, cuts, hardware and moving parts, in millimetres.

Axes: X is the width, Y the depth with the front at
-Y, Z up. A cabinet is centred on its origin in X and Y and stands on Z = 0.

A part is a box (or an extruded polygon) in its own frame, placed by `origin` and turned `rz`
radians about Z. A part may belong to a moving group (a door on its hinge, a drawer on its
slides): its coordinates are then still in the cabinet's frame, and the Blender layer puts the
group's pivot under it.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field


class WoodworkError(ValueError):
    """A combination that cannot be made. The message says what to change."""


@dataclass
class Cut:
    """A hole or pocket taken out of a part. Coordinates are in the part's own frame (lo/hi).

    kind 'cyl': a cylinder of diameter `d` from `a` to `b`.
    kind 'box': an axis-aligned box from `a` (min corner) to `b` (max corner).
    """
    kind: str
    a: tuple
    b: tuple
    d: float = 0.0


@dataclass
class Part:
    name: str                      # "Base 1 Side L": the cabinet's name, then the part
    role: str                      # side, top, bottom, back, shelf, divider, rail, plinth, door, ...
    lo: tuple = (0, 0, 0)          # box min corner, in the part's frame
    hi: tuple = (0, 0, 0)          # box max corner
    poly: list | None = None       # instead of a box: a polygon extruded along `axis` from lo to hi
    axis: str = "z"                # poly plane is normal to this axis; poly points are (u, v) of the other two in order
    span: tuple = (0, 0)           # extrusion range along `axis` for a poly
    origin: tuple = (0, 0, 0)      # the part's frame in the cabinet frame
    rz: float = 0.0                # turn about Z (radians) of the part's frame
    material: str = "Birch plywood"
    board: bool = True             # cut from a sheet or a worktop: goes into the cut list
    size: tuple | None = None      # (length along grain, width, thickness) for the cut list
    grain: bool = True             # length runs along the grain (when the material has one)
    banding: str = ""              # edges to band, OpenCutList style: "L1", "L2 W2", ...
    group: str | None = None       # moving group id ("Door 1"), or None when fixed
    cuts: list = field(default_factory=list)
    note: str = ""
    finish: str = ""               # visual finish for hardware / glass ("metal", "black", "brass", "glass")

    def corners(self):
        """The eight (or 2n for a poly) vertices in the cabinet frame."""
        if self.poly:
            pts = []
            for s in self.span:
                for u, v in self.poly:
                    pts.append(_unflat(self.axis, u, v, s))
        else:
            (x0, y0, z0), (x1, y1, z1) = self.lo, self.hi
            pts = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
        return [self.place(p) for p in pts]

    def place(self, p):
        c, s = math.cos(self.rz), math.sin(self.rz)
        x, y, z = p
        ox, oy, oz = self.origin
        return (ox + c * x - s * y, oy + s * x + c * y, oz + z)

    def extent(self):
        """Axis-aligned bounds in the cabinet frame: ((x0, y0, z0), (x1, y1, z1))."""
        pts = self.corners()
        return (tuple(min(p[i] for p in pts) for i in range(3)), tuple(max(p[i] for p in pts) for i in range(3)))

    def dims(self):
        """The part's own box size, before it is turned."""
        if self.poly:
            us = [u for u, _ in self.poly]
            vs = [v for _, v in self.poly]
            d = {self.axis: abs(self.span[1] - self.span[0])}
            o = _others(self.axis)
            d[o[0]] = max(us) - min(us)
            d[o[1]] = max(vs) - min(vs)
            return d["x"], d["y"], d["z"]
        return tuple(abs(self.hi[i] - self.lo[i]) for i in range(3))


def _others(axis):
    return {"x": ("y", "z"), "y": ("x", "z"), "z": ("x", "y")}[axis]


def _unflat(axis, u, v, s):
    if axis == "x":
        return (s, u, v)
    if axis == "y":
        return (u, s, v)
    return (u, v, s)


def box(name, role, x0, x1, y0, y1, z0, z1, **kw):
    """A part from two corners, in any order."""
    lo = (min(x0, x1), min(y0, y1), min(z0, z1))
    hi = (max(x0, x1), max(y0, y1), max(z0, z1))
    p = Part(name, role, lo, hi, **kw)
    if p.size is None and p.board:
        p.size = board_size(p.dims(), kw.get("grain_axis"))
    return p


def board_size(dims, grain_axis=None):
    """(length, width, thickness) from a box's dims: the thinnest is the thickness; the length is
    along `grain_axis` ('x', 'y' or 'z') if given, else the longer of the other two."""
    names = ("x", "y", "z")
    t_i = min(range(3), key=lambda i: dims[i])
    rest = [i for i in range(3) if i != t_i]
    if grain_axis is not None and names.index(grain_axis) in rest:
        l_i = names.index(grain_axis)
    else:
        l_i = max(rest, key=lambda i: dims[i])
    w_i = [i for i in rest if i != l_i][0]
    return (round(dims[l_i], 1), round(dims[w_i], 1), round(dims[t_i], 1))


def board(name, role, x0, x1, y0, y1, z0, z1, grain_axis=None, **kw):
    """A board: a box whose cut-list size has its length along `grain_axis`."""
    lo = (min(x0, x1), min(y0, y1), min(z0, z1))
    hi = (max(x0, x1), max(y0, y1), max(z0, z1))
    p = Part(name, role, lo, hi, **kw)
    if p.size is None:
        p.size = board_size(p.dims(), grain_axis)
    return p


@dataclass
class Hardware:
    """Something bought, not cut: counted in the cut list. `parts` are its display models."""
    item: str
    qty: float = 1
    unit: str = "pcs"
    parts: list = field(default_factory=list)


@dataclass
class Mover:
    """A moving group: a door on its hinge or a drawer on its slides.

    kind 'hinge': turns about a vertical axis through `pivot`, from 0 to `limit` degrees in the
    direction `sign` (+1 counter-clockwise seen from above). kind 'slide': moves along
    `direction` from 0 to `limit` mm. `parent` hangs it on another mover (a corner cabinet's
    folding door on the first one).
    """
    id: str
    kind: str
    pivot: tuple
    limit: float
    sign: float = 1.0
    direction: tuple = (0, -1, 0)
    parent: str | None = None


@dataclass
class Model:
    """A built cabinet (or worktop, base...): what the Blender layer turns into objects."""
    name: str
    kind: str = "cabinet"
    parts: list = field(default_factory=list)
    hardware: list = field(default_factory=list)
    movers: list = field(default_factory=list)
    size: tuple = (0, 0, 0)            # overall W, D, H of the footprint box (carcass, without panels)
    footprint: list = field(default_factory=list)   # floor outline (x, y), cabinet frame
    front_y: float = 0.0               # y of the carcass front (for worktops and placement)
    top_z: float = 0.0                 # top of the carcass
    notes: list = field(default_factory=list)
    segments: list = field(default_factory=list)   # runs for worktops and bases (cabinet.segments)
    corner: str = ""                   # a corner cabinet's return side: 'left' or 'right'

    def add(self, *parts):
        for p in parts:
            if p is None:
                continue
            self.parts.append(p)
        return parts[0] if len(parts) == 1 else parts

    def buy(self, item, qty=1, unit="pcs", parts=()):
        if qty <= 0:
            return
        self.hardware.append(Hardware(item, qty, unit, list(parts)))

    def part(self, name):
        for p in self.parts:
            if p.name == name:
                return p
        raise KeyError(name)

    def find(self, suffix):
        return [p for p in self.parts if p.name.endswith(suffix)]


def mirror_x(model):
    """Mirror a model left to right in place (a corner cabinet with its return on the left)."""
    for p in model.parts:
        p.origin = (-p.origin[0], p.origin[1], p.origin[2])
        p.rz = -p.rz
        if p.poly and p.axis == "x":
            p.span = (-p.span[1], -p.span[0])
        elif p.poly:
            p.poly = [(-u, v) for u, v in p.poly][::-1]
        else:
            p.lo, p.hi = (-p.hi[0], p.lo[1], p.lo[2]), (-p.lo[0], p.hi[1], p.hi[2])
        new = []
        for c in p.cuts:
            if c.kind == "cyl":
                new.append(Cut("cyl", (-c.a[0], c.a[1], c.a[2]), (-c.b[0], c.b[1], c.b[2]), c.d))
            else:
                new.append(Cut("box", (-c.b[0], c.a[1], c.a[2]), (-c.a[0], c.b[1], c.b[2])))
        p.cuts = new
    for mv in model.movers:
        mv.pivot = (-mv.pivot[0], mv.pivot[1], mv.pivot[2])
        mv.direction = (-mv.direction[0], mv.direction[1], mv.direction[2])
        if mv.kind == "hinge":
            mv.sign = -mv.sign
    model.footprint = [(-x, y) for x, y in model.footprint][::-1]
    return model


def contact(face, edge):
    """The joint between `edge`'s end and `face`'s face, for two axis-aligned boards that touch:
    (normal from edge into face, the face plane, the overlap rect in the other two axes)."""
    (f0, f1), (e0, e1) = face.extent(), edge.extent()
    best = None
    for ax in range(3):
        for sgn, plane, gap in ((1, f0[ax], abs(e1[ax] - f0[ax])), (-1, f1[ax], abs(e0[ax] - f1[ax]))):
            if gap > 0.6:
                continue
            others = [i for i in range(3) if i != ax]
            rect = []
            ok = True
            for i in others:
                a, b = max(f0[i], e0[i]), min(f1[i], e1[i])
                if b - a < 1:
                    ok = False
                rect.append((a, b))
            if ok:
                n = [0, 0, 0]
                n[ax] = sgn
                cand = (tuple(n), plane, tuple(rect))
                area = (rect[0][1] - rect[0][0]) * (rect[1][1] - rect[1][0])
                if best is None or area > best[0]:
                    best = (area, cand)
    return best[1] if best else None
