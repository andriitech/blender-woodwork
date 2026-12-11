"""Corner cabinets: L-shaped with a bi-fold pair of doors, or diagonal with one door.

Built with the return on the right (the run's back wall at +Y, the side wall at +X), then
mirrored when Corner is Left. The cabinet's frame is centred on its footprint's bounding box:
W along X (the back leg), R along Y (the return).
"""
import math

from . import fittings, fronts, joinery, materials
from .model import Model, Part, Mover, WoodworkError, board, board_size, contact, mirror_x
from .joinery import Joint


def build(c, cfg):
    name = c["name"]
    W, R, D, H = c["width"], c["return_"], c["depth"], c["height"]
    T, Tf, r = cfg["T"], cfg["Tf"], c["reveal"]
    mat = cfg["material"]
    band = "L1" if materials.get(mat).banding else ""
    inset = cfg["fronts"] == "inset"
    wall = c["wall_mount"] != "none"
    models, drill = cfg["hardware_models"], cfg["drill_holes"]
    diag = c["shape"] == "diagonal"
    if W < D + 150 or R < D + 150:
        raise WoodworkError(f"{name}: width and return must each be at least the depth + 150 mm ({D + 150:g})")
    ptype = cfg["plinth_type"]
    P = cfg["plinth_height"] if c["plinth"] in ("yes", "base") else 0.0
    if c["plinth"] != "yes":
        ptype = "base" if c["plinth"] == "base" else "none"
    z0 = 0.0 if ptype in ("board", "notched") else P

    m = Model(name, kind="corner", size=(W, R, H), top_z=H, corner=c["corner"])
    xc, yc = W / 2 - D, R / 2 - D          # the inner corner of the fronts
    off = cfg["cleat_thickness"] if c["wall_mount"] in ("cleat", "rail") else 0.0
    yb, xb = R / 2 - off, W / 2 - off      # the backs' outer faces
    if diag:
        m.footprint = [(-W / 2, yc), (-W / 2, R / 2), (W / 2, R / 2), (W / 2, -R / 2), (xc, -R / 2)]
    else:
        m.footprint = [(-W / 2, yc), (-W / 2, R / 2), (W / 2, R / 2), (W / 2, -R / 2), (xc, -R / 2), (xc, yc)]
    m.front_y = yc

    # ends and backs
    end = m.add(board(f"{name} End", "side", -W / 2, -W / 2 + T, yc, R / 2, z0, H, "z", material=mat, banding=band))
    endr = m.add(board(f"{name} End return", "side", xc, W / 2, -R / 2, -R / 2 + T, z0, H, "z", material=mat, banding=band))
    if ptype == "notched" and P > 0:
        sb = cfg["plinth_setback"]
        from .model import Cut
        end.cuts.append(Cut("box", (-W / 2 - 1, yc - 1, -1), (-W / 2 + T + 1, yc + sb, P)))
        endr.cuts.append(Cut("box", (xc - 1, -R / 2 - 1, -1), (xc + sb, -R / 2 + T + 1, P)))
    zb0, zb1 = P, P + T
    bz0 = zb1 if off else zb0
    bz1 = H - T if off else H
    back = m.add(board(f"{name} Back", "back", -W / 2 + T, xb - T, yb - T, yb, bz0, bz1, "z", material=mat))
    backr = m.add(board(f"{name} Back return", "back", xb - T, xb, -R / 2 + T, yb, bz0, bz1, "z", material=mat))

    # bottom, top, shelves: the floor of the corner
    a = (-W / 2 + T, yc)
    b = (xc, -R / 2 + T)

    def floor_poly(setback):
        if diag:
            n = _normal(a, b)
            pa = (a[0] - n[0] * setback, a[1] - n[1] * setback)
            pb = (b[0] - n[0] * setback, b[1] - n[1] * setback)
            return [pa, (-W / 2 + T, yb - (T if not off else T)), (xb - T, yb - T), (xb - T, -R / 2 + T), pb]
        return [(-W / 2 + T, yc + setback), (-W / 2 + T, yb - T), (xb - T, yb - T), (xb - T, -R / 2 + T),
                (xc + setback, -R / 2 + T), (xc + setback, yc + setback)]

    flats = []

    def flat(label, role, zlo, setback):
        if not diag and c["split"]:
            p1 = m.add(board(f"{name} {label}", role, -W / 2 + T, xb - T, yc + setback, yb - T, zlo, zlo + T, "x",
                             material=mat, banding=band))
            p2 = m.add(board(f"{name} {label} return", role, xc + setback, xb - T, -R / 2 + T, yc + setback, zlo, zlo + T,
                             "y", material=mat, banding=band))
            m.buy("Dowel, 8 x 60 mm", 2)
            flats.extend([p1, p2])
            return
        poly = floor_poly(setback)
        xs, ys = [p[0] for p in poly], [p[1] for p in poly]
        p = Part(f"{name} {label}", role, poly=poly, axis="z", span=(zlo, zlo + T), material=mat, banding=band,
                 size=board_size((max(xs) - min(xs), max(ys) - min(ys), T), "x"),
                 note="L-shaped, cut from one board" if not diag else "corner cut at 45 degrees")
        m.add(p)
        flats.append(p)

    flat("Bottom", "bottom", zb0, 0)
    flat("Top", "top", H - T, 0)
    inner_sb = (Tf if inset else 0) + 2
    ns = c["shelves"]
    zs = [zb1 + (H - T - zb1) * (k + 1) / (ns + 1) - T / 2 for k in range(ns)]
    for k, z in enumerate(zs):
        flat(f"Shelf {k + 1}", "shelf", z, inner_sb)
    if ns and c["shelf_pins"]:
        m.buy("Shelf pin, 5 mm", 6 * ns)
        if drill:
            end.cuts.extend(fittings.pin_rows(-W / 2 + T, -1, yc, yb - T, zb1, H - T, zs))
            endr.cuts.extend(_pins_return(xc, xb - T, -R / 2 + T, zb1, H - T, zs))

    # plinth
    if ptype == "board" and P > 0:
        sb = cfg["plinth_setback"]
        if diag:
            L = math.dist(a, b)
            ang = math.atan2(b[1] - a[1], b[0] - a[0])
            n = _normal(a, b)
            o = (a[0] - n[0] * sb, a[1] - n[1] * sb, 0)
            m.add(Part(f"{name} Plinth", "plinth", (0, 0, 0), (L, T, P), origin=o, rz=ang, material=mat,
                       size=board_size((L, T, P), "x")))
        else:
            m.add(board(f"{name} Plinth", "plinth", -W / 2 + T, xc + sb + T, yc + sb, yc + sb + T, 0, P, "x", material=mat))
            m.add(board(f"{name} Plinth return", "plinth", xc + sb, xc + sb + T, -R / 2 + T, yc + sb, 0, P, "y", material=mat))
    elif ptype in ("legs", "casters") and P > 0:
        pts = [(-W / 2 + 50, yc + 50), (-W / 2 + 50, R / 2 - 50), (W / 2 - 50, R / 2 - 50), (W / 2 - 50, -R / 2 + 50),
               (xc + 50, -R / 2 + 50)] + ([] if diag else [(xc + 50, yc + 50)])
        for i, (x, y) in enumerate(pts):
            if models:
                m.parts.extend(fittings.leg(f"{name} Leg {i + 1}", x, y, P) if ptype == "legs"
                               else fittings.caster(f"{name} Caster {i + 1}", x, y, P))
        m.buy(f"Adjustable leg, {P:g} mm" if ptype == "legs" else "Caster, locking", len(pts))

    # wall mount: a cleat along each wall
    if c["wall_mount"] in ("cleat", "rail"):
        ct, ch = cfg["cleat_thickness"], cfg["cleat_height"]
        m.add(board(f"{name} Cleat", "cleat", -W / 2 + T, W / 2 - ct, R / 2 - ct, R / 2, H - T - ch, H - T, "x", material=mat))
        m.add(board(f"{name} Cleat return", "cleat", W / 2 - ct, W / 2, -R / 2 + T, R / 2 - ct, H - T - ch, H - T, "y",
                    material=mat))
        m.buy("Wall screw, 5 x 70 mm", 6)

    # joinery: every board meeting another
    jm = cfg["joints"] if cfg["joints"] != "dado" else "dowels"
    joints = []
    uprights = [end, endr, back, backr]
    for f in flats:
        if f.role == "shelf" and c["shelf_pins"]:
            continue
        for u in uprights:
            j = _joint(u, f, jm)
            if j:
                joints.append(j)
    for f, e in ((end, back), (backr, back), (endr, backr)):
        j = _joint(f, e, jm)
        if j:
            joints.append(j)
    joinery.apply(m, joints, cfg, drill=drill, models=cfg["fastener_models"])

    # doors
    if c["corner_doors"] != "none":
        _doors(m, c, cfg, W, R, D, H, T, Tf, r, P, a, b, inset, wall, diag)

    if c["corner"] == "left":
        mirror_x(m)
    return m


def _normal(a, b):
    """The unit normal of the front line a -> b, pointing out of the corner into the room."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(dx, dy)
    # the room is on the right of a -> b (a at the left end, b at the return)
    return (dy / L, -dx / L)


def _pins_return(xc, x_in, y_face, z_from, z_to, zs):
    cuts = []
    rows = fittings.pin_rows(0, 1, xc, x_in, z_from, z_to, zs)
    for cut in rows:   # rows were made for a face normal to X; turn them to the return end's face (normal to Y)
        from .model import Cut
        (ax, ay, az), (bx, by, bz) = cut.a, cut.b
        cuts.append(Cut("cyl", (ay, y_face - (ax - 0), az), (by, y_face - (bx - 0), bz), cut.d))
    return cuts


def _joint(face, edge, method):
    hit = contact(face, edge)
    if not hit:
        return None
    normal, plane, rect = hit
    return Joint(face.name, edge.name, normal, plane, rect, method)


def _doors(m, c, cfg, W, R, D, H, T, Tf, r, P, a, b, inset, wall, diag):
    name = c["name"]
    xc, yc = W / 2 - D, R / 2 - D
    if inset:
        z0, z1 = P + T + r, H - T - r
    else:
        z0, z1 = P + r / 2, H - r / 2
    hinge_left = c["corner_doors"] == "hinged left"
    deg = cfg["hinge_opening"]
    if diag:
        n = _normal(a, b)
        ang = math.atan2(b[1] - a[1], b[0] - a[0])
        L = math.dist(a, b)
        out = 0 if inset else Tf
        o = (a[0] + n[0] * out, a[1] + n[1] * out, 0)
        if inset:
            o = (a[0] - n[0] * 0, a[1] - n[1] * 0, 0)
        u0, u1 = (r, L - r) if inset else (-T + r / 2, L + T - r / 2)
        hinge = "left" if hinge_left else "right"
        gid = "Door"
        fronts.build(m, f"{name} Door", "door", u0, u1, z0, z1, Tf, cfg, gid, o, ang, hinge, cfg["door_handles"], wall)
        pu = u0 if hinge == "left" else u1
        piv = _place(o, ang, (pu, 0, 0))
        m.movers.append(Mover(gid, "hinge", piv, min(deg, 95), -1.0 if hinge == "left" else 1.0))
        return
    # L-shaped: door 1 across the back leg, door 2 across the return; one hangs on the cabinet, the other folds on it
    face1 = yc - (0 if inset else Tf)
    face2 = xc - (0 if inset else Tf)
    d1 = (-W / 2 + (T + r if inset else r / 2), xc - (r if inset else 0))
    y_top2 = face1 - r if not inset else yc - r
    d2_len = y_top2 - (-R / 2 + (T + r if inset else r / 2))
    o1, o2 = (0, face1, 0), (face2, y_top2, 0)
    rz2 = -math.pi / 2
    if hinge_left:
        fronts.build(m, f"{name} Door", "door", d1[0], d1[1], z0, z1, Tf, cfg, "Door", o1, 0.0, "left", "none", wall)
        fronts.build(m, f"{name} Door return", "door", 0, d2_len, z0, z1, Tf, cfg, "Door return", o2, rz2, None,
                     cfg["door_handles"], wall)
        m.movers.append(Mover("Door", "hinge", (d1[0], face1, 0), min(deg, 100), -1.0))
        m.movers.append(Mover("Door return", "hinge", _place(o2, rz2, (0, 0, 0)), 90, -1.0, parent="Door"))
    else:
        fronts.build(m, f"{name} Door return", "door", 0, d2_len, z0, z1, Tf, cfg, "Door return", o2, rz2, "right",
                     "none", wall)
        fronts.build(m, f"{name} Door", "door", d1[0], d1[1], z0, z1, Tf, cfg, "Door", o1, 0.0, None,
                     cfg["door_handles"], wall)
        m.movers.append(Mover("Door return", "hinge", _place(o2, rz2, (d2_len, 0, 0)), min(deg, 100), 1.0))
        m.movers.append(Mover("Door", "hinge", (d1[1], face1, 0), 90, 1.0, parent="Door return"))
    m.buy("Hinge, bi-fold, 170 degrees", 2)


def _place(o, rz, p):
    c, s = math.cos(rz), math.sin(rz)
    return (o[0] + c * p[0] - s * p[1], o[1] + s * p[0] + c * p[1], o[2] + p[2])
