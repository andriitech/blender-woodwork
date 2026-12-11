"""Base: one frame of boards under a group of cabinets, which then stand on it with no plinth of
their own (Plinth: On a base). A front rail set back for the toe recess, a back rail, a stiffener
at every cabinet joint and at the ends, an optional kick board, and feet or casters.

Built in world coordinates from the cabinets as placed (see worktop.world_segments).
"""
from . import schema, materials, fittings
from .model import Model, WoodworkError, board_size, Part
from .worktop import world_segments, _runs, EPS


def build(spec, placed, settings):
    b = schema.check(schema.BASE, spec, "Base")
    s = schema.check(schema.SETTINGS, settings, "Woodwork settings")
    T = s["thickness"]
    mat = b["material"] or s["material"]
    kick_mat = s["front_material"] or mat
    materials.get(mat)
    h = b["height"]
    if not placed:
        raise WoodworkError("Base: pick a part of each cabinet that stands on it")
    m = Model(b["name"], kind="base")
    segs = [g for g in world_segments(placed) if g["covered"] and not g["name"].startswith("__")]
    pieces = []
    for run in _runs(segs):
        group = []
        for sg in run["segs"] + [None]:
            if sg is not None and group and sg["s0"] - group[-1]["s1"] < EPS:
                group.append(sg)
                continue
            if group:
                pieces.append((run, group))
            group = [sg] if sg is not None else []
    pieces.sort(key=lambda p: -(p[1][-1]["s1"] - p[1][0]["s0"]))
    frames = []
    for k, (run, group) in enumerate(pieces):
        s0, s1 = group[0]["s0"], group[-1]["s1"]
        depth = min(g["depth"] for g in group)
        frames.append(dict(run=run, s0=s0, s1=s1, back=run["back"], front=run["back"] - depth, group=group))
    # a corner: the shorter frame stops behind the longer one's front rail
    for i, A in enumerate(frames):
        for B in frames[i + 1:]:
            if A["run"]["facing"] in (B["run"]["facing"], tuple(-v for v in B["run"]["facing"])):
                continue
            a = B["run"]["a"]
            na = A["run"]["n"]
            k = na[0] * a[0] + na[1] * a[1]
            rail = (A["front"] + b["setback"] + 2 * T) * k
            if B["s0"] - EPS <= rail <= B["s1"] + EPS:
                if abs(rail - B["s0"]) < abs(rail - B["s1"]):
                    B["s0"] = rail
                else:
                    B["s1"] = rail
    n_feet = 0
    for k, f in enumerate(frames):
        run = f["run"]
        a, n = run["a"], run["n"]
        tag = "" if len(frames) == 1 else f" {k + 1}"

        def W(s0_, s1_, t0, t1, z0, z1, nm, role, material=mat, grain="s"):
            pts = [(s * a[0] + t * n[0], s * a[1] + t * n[1]) for s in (s0_, s1_) for t in (t0, t1)]
            xs, ys = [p[0] for p in pts], [p[1] for p in pts]
            L = abs(s1_ - s0_) if grain == "s" else abs(t1 - t0)
            Wd = z1 - z0
            p = Part(nm, role, (min(xs), min(ys), z0), (max(xs), max(ys), z1), material=material,
                     size=board_size((L, Wd, min(abs(s1_ - s0_), abs(t1 - t0))), "x"))
            m.parts.append(p)
            return p

        z0 = 0.0 if b["kind"] == "riser" else (25.0 if b["kind"] == "feet" else 75.0)
        tf = f["front"] + b["setback"]
        if b["kick_board"]:
            W(f["s0"], f["s1"], tf, tf + T, 0, h, f"{b['name']}{tag} Kick board", "plinth", kick_mat)
            tf += T
        W(f["s0"], f["s1"], tf, tf + T, z0, h, f"{b['name']}{tag} Front rail", "base")
        W(f["s0"], f["s1"], f["back"] - T, f["back"], z0, h, f"{b['name']}{tag} Back rail", "base")
        edges = sorted({round(v, 1) for g in f["group"] for v in (g["s0"], g["s1"]) if f["s0"] - 1 <= v <= f["s1"] + 1}
                       | {round(f["s0"], 1), round(f["s1"], 1)})
        for i, e in enumerate(edges):
            sa = min(max(e - T / 2, f["s0"]), f["s1"] - T)
            W(sa, sa + T, tf + T, f["back"] - T, z0, h, f"{b['name']}{tag} Stiffener {i + 1}", "base", grain="t")
        if b["kind"] != "riser":
            for e in (edges[0], edges[-1]) if len(edges) < 3 else edges:
                for t in (tf + T + 40, f["back"] - T - 40):
                    x, y = e * a[0] + t * n[0], e * a[1] + t * n[1]
                    if s["hardware_models"]:
                        m.parts.extend(fittings.leg(f"{b['name']} Foot", x, y, z0 + 1) if b["kind"] == "feet"
                                       else fittings.caster(f"{b['name']} Caster", x, y, z0))
                    n_feet += 1
    if n_feet:
        m.buy("Levelling foot, M10" if b["kind"] == "feet" else "Caster, locking", n_feet)
    m.buy("Wood screw, 4 x 50 mm", 4 * sum(1 for p in m.parts if p.board))
    m.top_z = h
    return m
