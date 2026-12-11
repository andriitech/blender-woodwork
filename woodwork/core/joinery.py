"""Joinery at build: where the fasteners of each carcass joint go, the holes they need, and what
to buy. A joint is one board's edge against another's face.
"""
import math
from dataclasses import dataclass

from .model import Cut
from .fittings import hole, cylinder

ITEMS = {
    "dowels": "Dowel, 8 x 35 mm",
    "confirmat": "Confirmat screw, 7 x 50 mm",
    "screws": "Wood screw, 4 x 50 mm",
    "pocket": "Pocket screw, 32 mm",
    "cam": "Cam lock and bolt, 15 mm",
    "biscuit": "Biscuit, #20",
    "domino": "Domino, 5 x 30 mm",
}


@dataclass
class Joint:
    face: str          # the board whose face takes the joint (a side)
    edge: str          # the board whose edge meets it (a top, a shelf)
    normal: tuple      # unit axis from the edge board into the face board, e.g. (-1, 0, 0)
    plane: float       # the face's coordinate along the normal's axis
    rect: tuple        # ((a0, a1), (b0, b1)): the contact on the face, in the two other axes (x, y, z order)
    method: str


def _axis(normal):
    return [i for i in range(3) if normal[i]][0]


def positions(joint, spacing):
    """Fastener points on the face plane: along the longer side of the contact, centred on the other."""
    ax = _axis(joint.normal)
    others = [i for i in range(3) if i != ax]
    (a0, a1), (b0, b1) = joint.rect
    along, across = (0, 1) if (a1 - a0) >= (b1 - b0) else (1, 0)
    rng = [(a0, a1), (b0, b1)]
    lo, hi = rng[along]
    mid = sum(rng[across]) / 2
    length = hi - lo
    if length <= 120:
        ts = [lo + length / 2]
    else:
        n = max(2, math.ceil((length - 100) / spacing) + 1)
        ts = [lo + 50 + (length - 100) * i / (n - 1) for i in range(n)]
    pts = []
    for t in ts:
        p = [0.0, 0.0, 0.0]
        p[ax] = joint.plane
        p[others[along]] = t
        p[others[across]] = mid
        pts.append(tuple(p))
    return pts


def apply(model, joints, settings, drill=True, models=False):
    """Drill the joints' holes, count their fasteners, and for a dado cut the groove and let the
    edge board into it."""
    spacing = settings.get("fastener_spacing", 150)
    counts = {}
    for j in joints:
        if j.method == "dado":
            _dado(model, j)
            continue
        if j.method not in ITEMS:
            continue
        face = model.part(j.face)
        edge = model.part(j.edge)
        t_face = min(face.dims())
        pts = positions(j, spacing)
        counts[j.method] = counts.get(j.method, 0) + len(pts)
        inn = j.normal
        out = tuple(-c for c in inn)
        for p in pts:
            if drill:
                if j.method == "dowels":
                    face.cuts.append(hole(p, inn, 8, min(12, t_face - 4)))
                    edge.cuts.append(hole(p, out, 8, 25))
                elif j.method == "confirmat":
                    face.cuts.append(hole(p, inn, 7, t_face + 2, out=0.5))
                    edge.cuts.append(hole(p, out, 5, 40))
                elif j.method == "screws":
                    face.cuts.append(hole(p, inn, 4, t_face + 2, out=0.5))
                    edge.cuts.append(hole(p, out, 3, 35))
                elif j.method == "cam":
                    edge.cuts.append(hole(p, out, 8, 34))
                elif j.method == "domino":
                    face.cuts.append(hole(p, inn, 5, 12))
                    edge.cuts.append(hole(p, out, 5, 18))
            if models:
                ax = _axis(inn)
                a = list(p)
                b = list(p)
                a[ax] = p[ax] + inn[ax] * min(12, t_face)
                b[ax] = p[ax] - inn[ax] * 23
                axis = "xyz"[ax]
                others = [i for i in range(3) if i != ax]
                model.parts.append(cylinder(f"{j.edge} fastener", axis, p[others[0]], p[others[1]], 4, a[ax], b[ax],
                                            "metal" if j.method != "dowels" else "rubber", None, 8))
    for method, n in counts.items():
        model.buy(ITEMS[method], n)


def _dado(model, j):
    """A groove a third of the face board deep, and the edge board that much longer into it."""
    face = model.part(j.face)
    edge = model.part(j.edge)
    t_face = min(face.dims())
    depth = round(t_face / 3, 1)
    ax = _axis(j.normal)
    s = j.normal[ax]
    lo, hi = list(edge.lo), list(edge.hi)
    if s > 0:
        hi[ax] += depth
    else:
        lo[ax] -= depth
    edge.lo, edge.hi = tuple(lo), tuple(hi)
    if edge.size:
        from .model import board_size
        grain = "xyz"[_grain_axis(edge)]
        edge.size = board_size(edge.dims(), grain)
    # the groove in the face: the edge board's section, from the face plane `depth` into it
    a, b = list(edge.lo), list(edge.hi)
    a[ax], b[ax] = sorted((j.plane, j.plane + s * depth))
    face.cuts.append(Cut("box", tuple(a), tuple(b)))


def _grain_axis(p):
    """The axis of the part's current length (its longest of the two non-thickness dims)."""
    d = p.dims()
    t = min(range(3), key=lambda i: d[i])
    rest = [i for i in range(3) if i != t]
    # keep the grain on the axis that held the length before: the one matching size[0] best
    if p.size:
        return min(rest, key=lambda i: abs(d[i] - p.size[0]))
    return max(rest, key=lambda i: d[i])
