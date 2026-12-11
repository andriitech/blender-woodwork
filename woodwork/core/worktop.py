"""Worktop over cabinets that stand in the room: kitchen runs joined in corners, or one island top.

Input: the cabinets as placed, each {"name", "segments" (cabinet.segments, cabinet frame),
"top_z", "x", "y", "rz"} (mm, radians). The worktop is built in world coordinates and stands on
the origin: it keeps its place when cabinets move, until it is made again.
"""
import math

from . import schema, materials
from .model import Model, Part, Cut, WoodworkError, board_size

EPS = 5.0


def _rot(rz, p):
    c, s = math.cos(rz), math.sin(rz)
    return (c * p[0] - s * p[1], s * p[0] + c * p[1])


def world_segments(placed):
    out = []
    for cab in placed:
        for sg in cab["segments"]:
            p0 = _rot(cab["rz"], sg["p0"])
            p1 = _rot(cab["rz"], sg["p1"])
            f = _rot(cab["rz"], sg["facing"])
            f = (round(f[0]), round(f[1]))
            if abs(f[0]) + abs(f[1]) != 1:
                raise WoodworkError(f"{cab['name']} is not square to the walls: a worktop needs quarter turns")
            p0 = (p0[0] + cab["x"], p0[1] + cab["y"])
            p1 = (p1[0] + cab["x"], p1[1] + cab["y"])
            a = (-f[1], f[0])           # along: left to right seen from the front
            n = (-f[0], -f[1])          # toward the wall
            s0, s1 = sorted((p0[0] * a[0] + p0[1] * a[1], p1[0] * a[0] + p1[1] * a[1]))
            back = p0[0] * n[0] + p0[1] * n[1]
            out.append(dict(name=cab["name"], facing=f, a=a, n=n, s0=s0, s1=s1, back=back, depth=sg["depth"],
                            proud=sg["proud"], covered=sg["covered"], top=cab["top_z"], gap=sg.get("gap", False)))
    return out


def _runs(segs):
    runs = []
    for sg in sorted(segs, key=lambda g: (g["facing"], round(g["back"]), g["s0"])):
        for r in runs:
            if r["facing"] == sg["facing"] and abs(r["back"] - sg["back"]) < EPS:
                r["segs"].append(sg)
                break
        else:
            runs.append(dict(facing=sg["facing"], a=sg["a"], n=sg["n"], back=sg["back"], segs=[sg]))
    for r in runs:
        r["segs"].sort(key=lambda g: g["s0"])
    return runs


class Rect:
    """A piece in run coordinates: s along the run, t across (toward the wall), and the run's axes."""

    def __init__(self, run, s0, s1, t_front, t_back, names):
        self.run, self.s0, self.s1, self.tf, self.tb, self.names = run, s0, s1, t_front, t_back, names
        self.free = [True, True]       # its left and right end are free (get the end overhangs)

    def world(self):
        a, n = self.run["a"], self.run["n"]
        pts = [(s * a[0] + t * n[0], s * a[1] + t * n[1]) for s, t in
               ((self.s0, self.tf), (self.s1, self.tf), (self.s1, self.tb), (self.s0, self.tb))]
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        return min(xs), max(xs), min(ys), max(ys)

    @property
    def length(self):
        return self.s1 - self.s0


def build(spec, placed, extra=None):
    w = schema.check(schema.WORKTOP, spec, "Worktop")
    extra = extra or {}
    overrides = extra.get("overrides") or {}
    if not placed:
        raise WoodworkError("Worktop: pick a part of each cabinet it goes over")
    segs = world_segments(placed)
    tops = {round(s["top"]) for s in segs if s["covered"] and not s["gap"]}
    if not tops:
        raise WoodworkError("Worktop: pick at least one cabinet, not only appliance spaces")
    if w["layout"] == "runs" and len(tops) > 1:
        raise WoodworkError(f"Worktop: the cabinets' tops are at different heights ({', '.join(map(str, sorted(tops)))} mm)")
    z0 = max(s["top"] for s in segs if not s["gap"])
    th = w["thickness"]
    mat = w["material"]
    materials.get(mat)
    m = Model(w["name"], kind="worktop")
    rects = _island(w, segs) if w["layout"] == "island" else _kitchen(w, segs, overrides)
    rects = _split_to_stock(rects, mat, w, placed, segs)
    rects.sort(key=lambda r: -r.length)
    names = [w["name"]] if len(rects) == 1 else [f"{w['name']} {i + 1}" for i in range(len(rects))]
    for nm, r in zip(names, rects):
        x0, x1, y0, y1 = r.world()
        p = Part(nm, "worktop", (x0, y0, z0), (x1, y1, z0 + th), material=mat,
                 size=(round(r.length, 1), round(r.tb - r.tf, 1), th), banding="",
                 note="over " + ", ".join(dict.fromkeys(r.names)))
        r.part = p
        m.parts.append(p)
    if w["cutout_length"] > 0 and w["cutout_width"] > 0:
        _cutout(w, rects, segs, z0, th, m)
    m.top_z = z0 + th
    return m


def _kitchen(w, segs, overrides):
    runs = _runs(segs)
    rects = []
    for run in runs:
        over = {}
        for sg in run["segs"]:
            over.update(overrides.get(sg["name"], {}))
        back_o = over.get("back", w["back_overhang"])
        front_t = run["back"] - max(sg["depth"] + sg["proud"] for sg in run["segs"]) - over.get("front", w["front_overhang"])
        piece, prev_stop = [], False
        for sg in run["segs"] + [None]:
            if sg is None or not sg["covered"]:
                if piece:
                    r = Rect(run, piece[0]["s0"], piece[-1]["s1"], front_t, run["back"] + back_o, [g["name"] for g in piece])
                    r.free = [not prev_stop, sg is None]
                    r.over = over
                    rects.append(r)
                piece = []
                prev_stop = True
                continue
            piece.append(sg)
    # corners: a piece's end that meets a run at right angles goes to that run's back edge
    for A in rects:
        for B in rects:
            if A is B or A.run["facing"] == B.run["facing"] or A.run["facing"] == tuple(-v for v in B.run["facing"]):
                continue
            ax0, ax1, ay0, ay1 = A.world()
            bx0, bx1, by0, by1 = B.world()
            if ax0 > bx1 + EPS or bx0 > ax1 + EPS or ay0 > by1 + EPS or by0 > ay1 + EPS:
                continue
            # which end of A is at B: B's along-run line is A's across line
            a = A.run["a"]
            b_back_s = B.tb * (B.run["n"][0] * a[0] + B.run["n"][1] * a[1])     # B's back edge in A's s
            b_front_s = B.tf * (B.run["n"][0] * a[0] + B.run["n"][1] * a[1])
            far = b_back_s if abs(b_back_s - (A.s0 + A.s1) / 2) > abs(b_front_s - (A.s0 + A.s1) / 2) else b_front_s
            if abs(far - A.s0) < abs(far - A.s1):
                A.s0 = min(A.s0, far)
                A.free[0] = False
            else:
                A.s1 = max(A.s1, far)
                A.free[1] = False
    # butt: the longer piece goes through; the shorter stops at its front edge
    done = set()
    for A in rects:
        for B in rects:
            if A is B or (id(B), id(A)) in done or A.run["facing"] == B.run["facing"] \
                    or A.run["facing"] == tuple(-v for v in B.run["facing"]):
                continue
            ax0, ax1, ay0, ay1 = A.world()
            bx0, bx1, by0, by1 = B.world()
            if ax0 >= bx1 - 0.1 or bx0 >= ax1 - 0.1 or ay0 >= by1 - 0.1 or by0 >= ay1 - 0.1:
                continue
            done.add((id(A), id(B)))
            long_, short = (A, B) if A.length >= B.length else (B, A)
            a = short.run["a"]
            ln = long_.run["n"]
            k = ln[0] * a[0] + ln[1] * a[1]
            cut = long_.tf * k                                   # long's front edge in short's s
            wall = long_.tb * k                                  # long's back edge: the short one's corner end
            if abs(wall - short.s0) < abs(wall - short.s1):
                short.s0 = cut
            else:
                short.s1 = cut
    for r in rects:
        over = getattr(r, "over", {})
        if r.free[0]:
            r.s0 -= over.get("left", w["left_overhang"])
        if r.free[1]:
            r.s1 += over.get("right", w["right_overhang"])
    return rects


def _island(w, segs):
    f = segs[0]["facing"]
    run = dict(facing=f, a=segs[0]["a"], n=segs[0]["n"], back=0)
    a, n = run["a"], run["n"]
    ss, ts = [], []
    for sg in segs:
        for s in (sg["s0"], sg["s1"]):
            pass
    # every segment's footprint corners in this run's axes
    for sg in segs:
        sa, sn = sg["a"], sg["n"]
        for s in (sg["s0"], sg["s1"]):
            for t in (sg["back"], sg["back"] - sg["depth"] - sg["proud"]):
                x, y = s * sa[0] + t * sn[0], s * sa[1] + t * sn[1]
                ss.append(x * a[0] + y * a[1])
                ts.append(x * n[0] + y * n[1])
    r = Rect(run, min(ss) - w["left_overhang"], max(ss) + w["right_overhang"], min(ts) - w["front_overhang"],
             max(ts) + w["back_overhang"], [s["name"] for s in segs])
    return [r]


def _split_to_stock(rects, mat, w, placed, segs):
    """Pieces longer (or deeper) than the stock are split: at a cabinet joint near the middle."""
    M = materials.get(mat)
    if M.worktop:
        max_l, max_d = M.stock
    else:
        max_l, max_d = M.sheet[0] - 20, M.sheet[1] - 20
    joints = sorted({round(v, 1) for s in segs for v in (s["s0"], s["s1"])})
    out = []
    for r in rects:
        todo = [r]
        while todo:
            q = todo.pop()
            if q.length <= max_l + 0.5:
                out.append(q)
                continue
            mid = (q.s0 + q.s1) / 2
            cands = [j for j in joints if q.s0 + 300 < j < q.s1 - 300 and j - q.s0 <= max_l and q.s1 - j <= max_l]
            cut = min(cands, key=lambda j: abs(j - mid)) if cands else mid
            a = Rect(q.run, q.s0, cut, q.tf, q.tb, q.names)
            b = Rect(q.run, cut, q.s1, q.tf, q.tb, q.names)
            todo += [a, b]
    # deeper than the stock: strips glued lengthwise (an island, a peninsula with seating)
    res = []
    for q in out:
        n = math.ceil((q.tb - q.tf) / max_d - 1e-6)
        d = (q.tb - q.tf) / n
        for i in range(n):
            piece = Rect(q.run, q.s0, q.s1, q.tf + i * d, q.tf + (i + 1) * d, q.names)
            piece.free = q.free
            res.append(piece)
    out = res
    return out


def _cutout(w, rects, segs, z0, th, m):
    over = w["cutout_over"]
    hits = [s for s in segs if s["name"] == over]
    if not hits:
        raise WoodworkError(f"Worktop cut-out: no cabinet named '{over}' under it")
    sg = hits[0]
    s_mid = (sg["s0"] + sg["s1"]) / 2
    for r in rects:
        if r.run["facing"] != sg["facing"] or not (r.s0 <= s_mid <= r.s1) or abs(r.run["back"] - sg["back"]) > EPS:
            continue
        L, D = w["cutout_length"], w["cutout_width"]
        t_mid = (r.tf + w["cutout_from_front"]) if w["cutout_from_front"] else (r.tf + r.tb) / 2
        if s_mid - L / 2 < r.s0 + 50 or s_mid + L / 2 > r.s1 - 50 or t_mid - D / 2 < r.tf + 30 or t_mid + D / 2 > r.tb - 30:
            raise WoodworkError("Worktop cut-out: it does not fit on the piece with 50 mm round it")
        a, n = r.run["a"], r.run["n"]

        def W_(s, t):
            return (s * a[0] + t * n[0], s * a[1] + t * n[1])

        rad = min(w["cutout_radius"], L / 2 - 1, D / 2 - 1)
        cuts = []
        for (sa, sb, ta, tb) in ((s_mid - L / 2 + rad, s_mid + L / 2 - rad, t_mid - D / 2, t_mid + D / 2),
                                 (s_mid - L / 2, s_mid + L / 2, t_mid - D / 2 + rad, t_mid + D / 2 - rad)):
            p, q = W_(sa, ta), W_(sb, tb)
            cuts.append(Cut("box", (min(p[0], q[0]), min(p[1], q[1]), z0 - 1), (max(p[0], q[0]), max(p[1], q[1]), z0 + th + 1)))
            if not rad:
                break
        if rad:
            for s in (s_mid - L / 2 + rad, s_mid + L / 2 - rad):
                for t in (t_mid - D / 2 + rad, t_mid + D / 2 - rad):
                    x, y = W_(s, t)
                    cuts.append(Cut("cyl", (x, y, z0 - 1), (x, y, z0 + th + 1), 2 * rad))
        r.part.cuts.extend(cuts)
        r.part.note += f"; cut-out {L:g} x {D:g} mm over {over}"
        return
    raise WoodworkError(f"Worktop cut-out: no piece over '{over}'")
