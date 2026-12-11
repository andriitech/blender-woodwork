"""The box cabinet: sides, bottom, top or top rails, back, dividers, shelves, plinth, wall mount,
doors and drawers with their hardware, and the joinery between the boards.

`build(spec, settings)` returns a Model in the cabinet's own frame (see model.py).
"""
from . import schema, materials, fittings, fronts, joinery
from .model import Model, Part, Cut, WoodworkError, board, board_size
from .joinery import Joint

EXTRA_KEYS = ("panels", "part_materials", "settings", "run", "anchor", "base", "bolts")


def back_grain(mat, width, height, trim=10.0):
    """Grain up the back, unless the back is wider than the sheet and fits lying down."""
    try:
        L, Wd = materials.get(mat).sheet
    except Exception:
        return "z"
    fit = lambda a, b: a <= L - 2 * trim and b <= Wd - 2 * trim
    return "x" if not fit(height, width) and fit(width, height) else "z"


def split_spec(spec):
    spec = dict(spec or {})
    extra = {k: spec.pop(k) for k in EXTRA_KEYS if k in spec}
    return spec, extra


def resolve(spec, settings):
    """The cabinet's own values with the design-wide settings filled in."""
    own, extra = split_spec(spec)
    s = schema.check(schema.SETTINGS, settings, "Woodwork settings")
    c = schema.check(schema.CABINET, own, "Cabinet")
    materials.load(_json_list(s.get("materials")))
    T = c["thickness"] or s["thickness"]
    mat = c["material"] or s["material"]
    cfg = dict(s)
    cfg.update({
        "T": T, "material": mat,
        "front_material": c["front_material"] or s["front_material"] or mat,
        "drawer_material": s["drawer_material"] or mat,
        "Tf": s["front_thickness"] or T,
        "front_style": s["front_style"] if c["front_style"] == "settings" else c["front_style"],
        "door_handles": s["door_handles"] if c["door_handles"] == "settings" else c["door_handles"],
        "drawer_handles": s["drawer_handles"] if c["drawer_handles"] == "settings" else c["drawer_handles"],
    })
    for m in (mat, cfg["front_material"], cfg["drawer_material"]):
        materials.get(m)
    return c, cfg, extra


def _json_list(text):
    import json
    if not text:
        return []
    if isinstance(text, list):
        return text
    return json.loads(text)


def drawer_heights(c, zone, r):
    """Front heights from the top for drawers only: drawer_heights, else drawer_height for the top one
    and the others equal."""
    n = c["drawers"]
    hs = []
    if c["drawer_heights"].strip():
        hs = [float(x) for x in c["drawer_heights"].replace(";", ",").split(",") if x.strip()]
        if len(hs) != n:
            raise WoodworkError(f"Drawer heights: {len(hs)} given for {n} drawers")
    else:
        hs = [0.0] * n
        if c["drawer_height"]:
            hs[0] = c["drawer_height"]
    fixed = sum(h for h in hs if h)
    free = [i for i, h in enumerate(hs) if not h]
    room = zone - r * (n - 1) - fixed
    if free:
        share = room / len(free)
        if share < 80:
            raise WoodworkError(f"Drawers: {n} drawers leave {share:.0f} mm a front; at least 80 is needed. "
                                f"Make the cabinet taller or use fewer drawers")
        for i in free:
            hs[i] = share
    elif abs(room) > 0.5:
        raise WoodworkError(f"Drawer heights add up to {fixed:.0f} mm; the fronts' zone is {zone - r * (n - 1):.0f}. "
                            f"Set one to 0 to take the rest")
    for h in hs:
        if h < 80:
            raise WoodworkError(f"Drawer front height {h:.0f} mm: at least 80 mm, as the box needs room")
    return hs


def build(spec, settings=None):
    c, cfg, extra = resolve(spec, settings or {})
    if c["shape"] in ("L-shaped", "diagonal"):
        from . import corner
        m = corner.build(c, cfg)
    elif c["shape"] == "gap":
        m = gap(c, cfg)
    else:
        m = box_cabinet(c, cfg)
    from . import panel
    for p in extra.get("panels", []) or []:
        panel.add(m, c, cfg, p)
    bolt_holes(m, c, cfg, extra.get("bolts") or [])
    m.segments = segments(c, cfg)
    for suffix, material in (extra.get("part_materials") or {}).items():
        for p in m.parts:
            if p.board and (p.name == suffix or p.name == f"{c['name']} {suffix}"):
                p.material = material
    return m


def segments(c, cfg):
    """The cabinet's runs for a worktop or a base: each a back line p0 -> p1 (left to right seen from
    the front), the way its front faces, its depth and how far its fronts stand proud."""
    W, D = c["width"], c["depth"]
    proud = 0.0
    if cfg["fronts"] == "overlay" and (c["doors"] or c["drawers"] or c["shape"] in ("L-shaped", "diagonal")):
        proud = cfg["Tf"]
    if c["shape"] in ("L-shaped", "diagonal"):
        R = c["return_"]
        segs = [dict(p0=(-W / 2, R / 2), p1=(W / 2, R / 2), facing=(0, -1), depth=D, proud=proud, covered=True)]
        if c["corner"] == "right":
            segs.append(dict(p0=(W / 2, R / 2), p1=(W / 2, -R / 2), facing=(-1, 0), depth=D, proud=proud, covered=True))
        else:
            segs.append(dict(p0=(-W / 2, -R / 2), p1=(-W / 2, R / 2), facing=(1, 0), depth=D, proud=proud, covered=True))
        return segs
    covered = c["covered"] if c["shape"] == "gap" else True
    return [dict(p0=(-W / 2, D / 2), p1=(W / 2, D / 2), facing=(0, -1), depth=D, proud=proud, covered=covered,
                 gap=c["shape"] == "gap")]


def bolt_holes(m, c, cfg, bolts):
    """Counterbored M6 connector bolt holes through a side, where another cabinet stands against it."""
    from .fittings import hole
    for b in bolts:
        side = next((p for p in m.parts if p.name == f"{c['name']} Side {b['side']}"), None)
        if side is None:
            continue
        x_out = side.lo[0] if b["side"] == "L" else side.hi[0]
        inward = (1, 0, 0) if b["side"] == "L" else (-1, 0, 0)
        t = side.hi[0] - side.lo[0]
        for y, z in b["points"]:
            if cfg["drill_holes"]:
                side.cuts.append(hole((x_out, y, z), inward, 7, t + 2, out=1))
                if b.get("head"):
                    x_in = side.hi[0] if b["side"] == "L" else side.lo[0]
                    side.cuts.append(hole((x_in, y, z), tuple(-v for v in inward), 13, 3, out=1))
        if b.get("head"):
            m.buy("Connector bolt, M6 x 40, with sleeve nut", len(b["points"]))


def gap(c, cfg):
    """An appliance space: no boards, a place in a run (and a plain box to see it)."""
    W, H, D = c["width"], c["height"], c["depth"]
    m = Model(c["name"], kind="gap", size=(W, D, H), front_y=-D / 2, top_z=H)
    m.footprint = [(-W / 2, -D / 2), (W / 2, -D / 2), (W / 2, D / 2), (-W / 2, D / 2)]
    if c["placeholder"]:
        m.parts.append(fittings.solid(f"{c['name']} {c['appliance']}", -W / 2 + 3, W / 2 - 3, -D / 2 - 20, D / 2 - 20,
                                      0, H - (5 if c["covered"] else 0), "metal"))
    return m


def box_cabinet(c, cfg):
    name = c["name"]
    W, H, D = c["width"], c["height"], c["depth"]
    T, Tf, r = cfg["T"], cfg["Tf"], c["reveal"]
    mat = cfg["material"]
    band = "L1" if materials.get(mat).banding else ""
    inset = cfg["fronts"] == "inset"
    wall = c["wall_mount"] != "none"
    models, drill = cfg["hardware_models"], cfg["drill_holes"]
    jm, jin = cfg["joints"], cfg["joints_inside"]

    if W < 2 * T + 50 or D < 4 * T or H < 2 * T + 50:
        raise WoodworkError(f"{name}: {W:g} x {H:g} x {D:g} is too small for {T:g} mm boards")
    # plinth
    ptype = cfg["plinth_type"]
    if c["plinth"] == "yes":
        P = cfg["plinth_height"]
    elif c["plinth"] == "base":
        P, ptype = cfg["plinth_height"], "base"
    else:
        P, ptype = 0.0, "none"
    if ptype == "casters" and P < 50:
        raise WoodworkError(f"{name}: casters need a plinth of at least 50 mm")
    if H - P < 2 * T + 50:
        raise WoodworkError(f"{name}: the plinth leaves no room for the carcass")
    top_mode = c["top"]
    if top_mode == "auto":
        top_mode = "rails" if (not wall and H < 1200 and P > 0) else "full"

    m = Model(name, size=(W, D, H), front_y=-D / 2, top_z=H)
    m.footprint = [(-W / 2, -D / 2), (W / 2, -D / 2), (W / 2, D / 2), (-W / 2, D / 2)]
    joints = []

    # the back and what it leaves inside
    back = cfg["back"]
    bt = cfg["back_thickness"]
    off = cfg["cleat_thickness"] if c["wall_mount"] in ("cleat", "rail") else 0.0
    gd = round(min(8.0, T / 2 - 1), 1)               # groove depth into the boards
    g = 12.0 + off                                     # groove's distance from the rear
    rear = D / 2                                       # rear of sides, bottom, top
    if back == "overlay" and not off:
        rear = D / 2 - bt
    if back == "groove":
        rear_in = D / 2 - g - bt
    elif back == "rabbet":
        rear_in = D / 2 - bt - off
    elif back == "overlay":
        rear_in = rear - (off and bt)
    elif back == "rails":
        rear_in = D / 2 - T - off
    else:
        rear_in = D / 2 - off
    front_in = -D / 2 + (Tf if inset else 0)

    side_z0 = 0.0 if ptype in ("board", "notched") else P
    xL, xR = -W / 2 + T, W / 2 - T                      # inside faces of the sides

    # sides
    for s, (x0, x1) in (("L", (-W / 2, xL)), ("R", (xR, W / 2))):
        p = board(f"{name} Side {s}", "side", x0, x1, -D / 2, rear, side_z0, H, "z", material=mat, banding=band)
        if ptype == "notched" and P > 0:
            sb = cfg["plinth_setback"]
            p.cuts.append(Cut("box", (x0 - 1, -D / 2 - 1, -1), (x1 + 1, -D / 2 + sb, P)))
            p.note = "toe-kick notch cut out; sizes are before the notch"
        m.add(p)

    # bottom and top
    zb0, zb1 = P, P + T
    m.add(board(f"{name} Bottom", "bottom", xL, xR, -D / 2, rear, zb0, zb1, "x", material=mat, banding=band))
    for s in "LR":
        joints.append(_side_joint(m, name, s, f"{name} Bottom", jm, W, T))
    if top_mode == "full":
        m.add(board(f"{name} Top", "top", xL, xR, -D / 2, rear, H - T, H, "x", material=mat, banding=band))
        top_names = [f"{name} Top"]
    else:
        m.add(board(f"{name} Rail front", "rail", xL, xR, -D / 2, -D / 2 + 100, H - T, H, "x", material=mat, banding=band))
        m.add(board(f"{name} Rail back", "rail", xL, xR, rear_in - 100, rear_in, H - T, H, "x", material=mat))
        top_names = [f"{name} Rail front", f"{name} Rail back"]
    for t in top_names:
        for s in "LR":
            joints.append(_side_joint(m, name, s, t, jm, W, T))
    z_in0, z_in1 = zb1, H - T

    # back
    if back == "groove":
        y0, y1 = D / 2 - g - bt, D / 2 - g
        zt = (H - T + gd) if top_mode == "full" else H
        m.add(board(f"{name} Back", "back", xL - gd, xR + gd, y0, y1, zb1 - gd, zt,
                    back_grain(mat, xR - xL + 2 * gd, zt - zb1 + gd), material=mat))
        if drill:
            m.part(f"{name} Side L").cuts.append(Cut("box", (xL - gd, y0 - 0.5, side_z0 - 1), (xL + 0.01, y1 + 0.5, H + 1)))
            m.part(f"{name} Side R").cuts.append(Cut("box", (xR - 0.01, y0 - 0.5, side_z0 - 1), (xR + gd, y1 + 0.5, H + 1)))
            m.part(f"{name} Bottom").cuts.append(Cut("box", (xL - 1, y0 - 0.5, zb1 - gd), (xR + 1, y1 + 0.5, zb1 + 0.01)))
            if top_mode == "full":
                m.part(f"{name} Top").cuts.append(Cut("box", (xL - 1, y0 - 0.5, H - T - 0.01), (xR + 1, y1 + 0.5, H - T + gd)))
    elif back == "rabbet":
        y0, y1 = D / 2 - bt - off, D / 2 - off
        m.add(board(f"{name} Back", "back", -W / 2 + T / 2, W / 2 - T / 2, y0, y1, P, H,
                    back_grain(mat, W - T, H - P), material=mat))
        for p in (f"{name} Bottom", *([f"{name} Top"] if top_mode == "full" else [])):
            m.part(p).hi = (m.part(p).hi[0], y0, m.part(p).hi[2])
            m.part(p).size = board_size(m.part(p).dims(), "x")
        if drill:
            m.part(f"{name} Side L").cuts.append(Cut("box", (-W / 2 + T / 2, y0, side_z0 - 1), (xL + 1, y1 + 1, H + 1)))
            m.part(f"{name} Side R").cuts.append(Cut("box", (xR - 1, y0, side_z0 - 1), (W / 2 - T / 2, y1 + 1, H + 1)))
    elif back == "overlay":
        y0 = rear if not off else D / 2 - off - bt
        m.add(board(f"{name} Back", "back", -W / 2, W / 2, y0, y0 + bt, P, H, back_grain(mat, W, H - P), material=mat))
        if off:
            m.notes.append("overlay back stands the cleat's thickness off the wall")
    elif back == "rails":
        y0, y1 = D / 2 - T - off, D / 2 - off
        m.add(board(f"{name} Back rail bottom", "rail", xL, xR, y0, y1, zb1, zb1 + 100, "x", material=mat))
        zt = (H - T) if top_mode == "full" else H - T
        m.add(board(f"{name} Back rail top", "rail", xL, xR, y0, y1, zt - 100, zt, "x", material=mat))
        for t in ("Back rail bottom", "Back rail top"):
            for s in "LR":
                joints.append(_side_joint(m, name, s, f"{name} {t}", jm, W, T))

    # wall mount
    if c["wall_mount"] == "cleat":
        ct, ch = cfg["cleat_thickness"], cfg["cleat_height"]
        za1 = (H - T) if top_mode == "full" else H
        za0 = za1 - ch
        ya, yb = D / 2 - ct, D / 2
        m.add(Part(f"{name} Cleat", "cleat", poly=[(ya, za0), (yb, za0 + ct), (yb, za1), (ya, za1)], axis="x",
                   span=(xL, xR), material=mat, size=(round(xR - xL, 1), ch, ct), note="one edge bevelled 45 degrees"))
        m.add(Part(f"{name} Wall cleat", "cleat", poly=[(ya, za0 - ch + ct), (yb, za0 - ch + ct), (yb, za0 + ct), (ya, za0)],
                   axis="x", span=(xL, xR), material=mat, size=(round(xR - xL, 1), ch, ct),
                   note="screwed to the wall; one edge bevelled 45 degrees"))
        m.buy("Wall screw, 5 x 70 mm", max(2, round((xR - xL) / 400) + 1))
    elif c["wall_mount"] == "rail":
        ct = cfg["cleat_thickness"]
        za1 = (H - T) if top_mode == "full" else H
        m.add(board(f"{name} Hanging rail", "rail", xL, xR, D / 2 - ct, D / 2, za1 - 100, za1, "x", material=mat))
        for s in "LR":
            joints.append(_side_joint(m, name, s, f"{name} Hanging rail", jm, W, T))
        m.buy("Cabinet hanger, steel", 2)
        m.buy("Steel wall rail", round((W) / 1000, 2), "m")

    # plinth
    if ptype == "board" and P > 0:
        sb = cfg["plinth_setback"]
        m.add(board(f"{name} Plinth", "plinth", xL, xR, -D / 2 + sb, -D / 2 + sb + T, 0, P, "x", material=mat))
        for s in "LR":
            joints.append(_side_joint(m, name, s, f"{name} Plinth", jm, W, T))
    elif ptype in ("legs", "casters") and P > 0:
        n_x = 3 if W > 900 else 2
        xs = [-W / 2 + 50 + (W - 100) * i / (n_x - 1) for i in range(n_x)]
        if ptype == "casters":
            xs = [-W / 2 + T + 50 + (W - 2 * T - 100) * i / (n_x - 1) for i in range(n_x)]
        for i, (x, y) in enumerate((x, y) for y in (-D / 2 + 50, D / 2 - 50) for x in xs):
            if ptype == "legs":
                if models:
                    m.parts.extend(fittings.leg(f"{name} Leg {i + 1}", x, y, P))
            else:
                if models:
                    m.parts.extend(fittings.caster(f"{name} Caster {i + 1}", x, y, P))
        m.buy(f"Adjustable leg, {P:g} mm" if ptype == "legs" else "Caster, locking", 2 * n_x)

    # dividers and compartments
    nd = c["dividers"]
    inner_w = xR - xL
    cw = (inner_w - nd * T) / (nd + 1)
    if cw < 50:
        raise WoodworkError(f"{name}: {nd} dividers leave {cw:.0f} mm compartments")
    comps = []
    x = xL
    for i in range(nd + 1):
        comps.append((x, x + cw))
        x += cw
        if i < nd:
            m.add(board(f"{name} Divider {i + 1}", "divider", x, x + T, front_in, rear_in, z_in0, z_in1, "z",
                        material=mat, banding=band))
            for t in [f"{name} Bottom"] + ([f"{name} Top"] if top_mode == "full" else []):
                joints.append(_flat_joint(m, f"{name} Divider {i + 1}", t, jin))
            x += T
    if c["drawers"] and nd:
        raise WoodworkError(f"{name}: drawers go in a cabinet without dividers")

    # fronts: zones
    cfg_front = dict(cfg)
    if inset:
        fu0, fu1, fz0, fz1 = xL + r, xR - r, z_in0 + r, z_in1 - r
        y_face = -D / 2
    else:
        fu0, fu1, fz0, fz1 = -W / 2 + r / 2, W / 2 - r / 2, P + r / 2, H - r / 2
        y_face = -D / 2 - Tf
    origin = (0, y_face, 0)
    nd_doors = c["doors"]
    if nd_doors not in (0, 1, 2, nd + 1):
        raise WoodworkError(f"{name}: give 0, 1 or 2 doors, or as many doors as compartments ({nd + 1}, one more than the dividers)")
    open_deg = cfg["hinge_opening"]

    door_zone = (fz0, fz1)
    drawers = c["drawers"]
    shelf_zone = (z_in0, z_in1)
    if drawers:
        if nd_doors:
            dh = c["drawer_height"] or 150
            if dh < 100:
                raise WoodworkError(f"{name}: a drawer front beside doors is at least 100 mm")
            hs = [dh] * drawers
            total = sum(hs) + r * drawers
            if fz1 - fz0 - total < 150:
                raise WoodworkError(f"{name}: {drawers} drawers of {dh:g} mm leave no room for the doors")
            if c["drawers_at"] == "top":
                tops = [fz1 - sum(hs[:i]) - r * i for i in range(drawers)]
                door_zone = (fz0, fz1 - total)
                gap_z = door_zone[1] + r / 2
                shelf_zone = (z_in0, gap_z - T / 2)
            else:
                tops = [fz0 + total - r - sum(hs[:i]) - r * i for i in range(drawers)]
                door_zone = (fz0 + total, fz1)
                gap_z = door_zone[0] - r / 2
                shelf_zone = (gap_z + T / 2, z_in1)
            m.add(board(f"{name} Rail", "rail", xL, xR, front_in, front_in + 100, gap_z - T / 2, gap_z + T / 2, "x",
                        material=mat, banding=band))
            for s in "LR":
                joints.append(_side_joint(m, name, s, f"{name} Rail", jm, W, T))
        else:
            hs = drawer_heights(c, fz1 - fz0, r)
            tops = [fz1 - sum(hs[:i]) - r * i for i in range(drawers)]
            door_zone = None
            shelf_zone = None
        for i, (top, h) in enumerate(zip(tops, hs)):
            _drawer(m, c, cfg_front, i + 1, fu0, fu1, top - h, top, xL, xR, front_in, rear_in, z_in0, z_in1,
                    y_face, origin, inset, wall)

    # shelves
    if shelf_zone and c["shelves"]:
        a, b = shelf_zone
        ns = c["shelves"]
        sy0 = front_in + (2 if c["shelf_pins"] else 0)
        sy1 = rear_in - 2
        zs = [a + (b - a) * (k + 1) / (ns + 1) - T / 2 for k in range(ns)]
        for ci, (c0, c1) in enumerate(comps):
            for k, z in enumerate(zs):
                tag = f"{name} Shelf {k + 1}" if len(comps) == 1 else f"{name} Shelf {ci + 1}.{k + 1}"
                gap_ = 1.0 if c["shelf_pins"] else 0.0
                m.add(board(tag, "shelf", c0 + gap_, c1 - gap_, sy0, sy1, z, z + T, "x", material=mat, banding=band))
                if not c["shelf_pins"]:
                    for face in _faces_of(m, name, ci, nd):
                        joints.append(_inner_joint(m, face, tag, jin, c0, c1))
        if c["shelf_pins"]:
            pins = 0
            for ci, (c0, c1) in enumerate(comps):
                for face, x_face, inward in _pin_faces(m, name, ci, nd, c0, c1):
                    cuts = fittings.pin_rows(x_face, inward, front_in, rear_in, a, b, [z for z in zs])
                    if drill:
                        m.part(face).cuts.extend(cuts)
                pins += 4 * ns
            m.buy("Shelf pin, 5 mm", pins)

    # doors
    if nd_doors and door_zone:
        dz0, dz1 = door_zone
        doors = _door_layout(c, nd_doors, nd, comps, fu0, fu1, r, inset, T)
        hinge_zs_all = []
        for i, (u0, u1, hinge) in enumerate(doors):
            dn = f"{name} Door" + ("" if len(doors) == 1 else (" " + ("LR"[i] if len(doors) == 2 else str(i + 1))))
            gid = dn.replace(f"{name} ", "")
            fronts.build(m, dn, "door", u0, u1, dz0, dz1, Tf, cfg_front, gid, origin, 0.0, hinge,
                         cfg["door_handles"], wall)
            px = u0 if hinge == "left" else u1
            m.movers.append(_hinge(gid, px, y_face, open_deg, hinge))
            hinge_zs_all.append((hinge, u0, u1, fittings.hinge_zs(dz0, dz1)))
        # hinge plates on the sides (and dividers for middle doors)
        for hinge, u0, u1, zs in hinge_zs_all:
            target, x_face, inward = _plate_face(m, name, hinge, u0, u1, comps, nd, xL, xR, T)
            if target and drill:
                m.part(target).cuts.extend(fittings.plate_holes(x_face, inward, front_in, zs))

    joinery.apply(m, [j for j in joints if j], cfg, drill=drill, models=cfg["fastener_models"])
    return m


def _hinge(gid, px, y_face, open_deg, hinge, parent=None):
    from .model import Mover
    return Mover(gid, "hinge", (px, y_face, 0), open_deg, -1.0 if hinge == "left" else 1.0, parent=parent)


def _door_layout(c, n, nd, comps, fu0, fu1, r, inset, T):
    first = c["first_hinge"]
    if n == 1:
        return [(fu0, fu1, first)]
    if n == 2 and nd + 1 != 2:
        mid = (fu0 + fu1) / 2
        return [(fu0, mid - r / 2, "left"), (mid + r / 2, fu1, "right")]
    out = []
    for i, (c0, c1) in enumerate(comps):
        if inset:
            u0, u1 = c0 + r, c1 - r
        else:
            u0 = fu0 if i == 0 else c0 - T / 2 + r / 2
            u1 = fu1 if i == n - 1 else c1 + T / 2 - r / 2
        if n == 2:
            hinge = "left" if i == 0 else "right"
        elif i == 0:
            hinge = "left"
        elif i == n - 1:
            hinge = "right"
        else:
            hinge = first if i % 2 == 1 else ("right" if first == "left" else "left")
        out.append((u0, u1, hinge))
    return out


def _plate_face(m, name, hinge, u0, u1, comps, nd, xL, xR, T):
    """The board a door's hinge plates screw to: the side, or the divider beside it."""
    if hinge == "left":
        x = u0
        if x <= xL + T:
            return f"{name} Side L", xL, -1
        for i in range(nd):
            d0 = comps[i][1]
            if abs(d0 + T - x) < T * 1.5 or abs(d0 - x) < T * 1.5:
                return f"{name} Divider {i + 1}", d0 + T, -1
    else:
        x = u1
        if x >= xR - T:
            return f"{name} Side R", xR, 1
        for i in range(nd):
            d0 = comps[i][1]
            if abs(d0 - x) < T * 1.5 or abs(d0 + T - x) < T * 1.5:
                return f"{name} Divider {i + 1}", d0, 1
    return None, 0, 0


def _faces_of(m, name, ci, nd):
    left = f"{name} Side L" if ci == 0 else f"{name} Divider {ci}"
    right = f"{name} Side R" if ci == nd else f"{name} Divider {ci + 1}"
    return left, right


def _pin_faces(m, name, ci, nd, c0, c1):
    left, right = _faces_of(m, name, ci, nd)
    return [(left, c0, -1), (right, c1, 1)]


def _side_joint(m, name, s, other, method, W, T):
    """`other`'s end against Side s."""
    side = m.part(f"{name} Side {s}")
    o = m.part(other)
    if s == "L":
        normal, plane = (-1, 0, 0), side.hi[0]
    else:
        normal, plane = (1, 0, 0), side.lo[0]
    rect = ((o.lo[1], o.hi[1]), (o.lo[2], o.hi[2]))
    return Joint(side.name, o.name, normal, plane, rect, method)


def _flat_joint(m, upright, flat, method):
    """An upright's end (a divider) on a flat board's face (bottom: below it, top: above)."""
    u, f = m.part(upright), m.part(flat)
    below = f.hi[2] <= u.lo[2] + 0.01
    normal, plane = ((0, 0, -1), f.hi[2]) if below else ((0, 0, 1), f.lo[2])
    rect = ((u.lo[0], u.hi[0]), (u.lo[1], u.hi[1]))
    return Joint(f.name, u.name, normal, plane, rect, method)


def _inner_joint(m, face, shelf, method, c0, c1):
    if method == "none":
        return None
    f, s = m.part(face), m.part(shelf)
    if abs(f.hi[0] - c0) < 0.5:
        normal, plane = (-1, 0, 0), f.hi[0]
    else:
        normal, plane = (1, 0, 0), f.lo[0]
    return Joint(f.name, s.name, normal, plane, ((s.lo[1], s.hi[1]), (s.lo[2], s.hi[2])), method)


def _drawer(m, c, cfg, i, fu0, fu1, fz0, fz1, xL, xR, front_in, rear_in, z_in0, z_in1, y_face, origin, inset, wall):
    name = c["name"]
    gid = f"Drawer {i}"
    dn = f"{name} {gid}"
    bt, bbt = cfg["drawer_box_thickness"], cfg["drawer_bottom_thickness"]
    dmat = cfg["drawer_material"]
    integrated = cfg["drawer_front"] == "integrated"
    models, drill = cfg["hardware_models"], cfg["drill_holes"]
    if cfg["slide"] == "side":
        play = fittings.SLIDE_T
    else:
        play = fittings.UNDERMOUNT_PLAY
    bx0, bx1 = xL + play, xR - play
    room = rear_in - front_in - 10
    L = fittings.slide_length(room)
    if L is None:
        raise WoodworkError(f"{name}: {room:.0f} mm of depth is too shallow for a drawer slide (250 mm)")
    by0 = front_in + 2
    by1 = by0 + L
    bz0 = max(fz0, z_in0) + (5 if cfg["slide"] == "side" else 14)
    bz1 = min(fz1 - 25, z_in1 - 10)
    if bz1 - bz0 < 50:
        raise WoodworkError(f"{name}: drawer {i}'s box would be {bz1 - bz0:.0f} mm high; make the front taller")
    # the front (or the box's own front, integrated)
    fronts.build(m, f"{dn} Front", "drawer_front", fu0, fu1, fz0, fz1, cfg["Tf"], cfg, gid, origin, 0.0, None,
                 cfg["drawer_handles"], wall)
    # the box
    m.add(board(f"{dn} Side L", "drawer_side", bx0, bx0 + bt, by0, by1, bz0, bz1, "y", material=dmat, group=gid))
    m.add(board(f"{dn} Side R", "drawer_side", bx1 - bt, bx1, by0, by1, bz0, bz1, "y", material=dmat, group=gid))
    if not integrated:
        m.add(board(f"{dn} Box front", "drawer_box", bx0 + bt, bx1 - bt, by0, by0 + bt, bz0, bz1, "x", material=dmat,
                    group=gid))
    m.add(board(f"{dn} Back", "drawer_box", bx0 + bt, bx1 - bt, by1 - bt, by1, bz0, bz1, "x", material=dmat, group=gid))
    gz = bz0 + 10
    m.add(board(f"{dn} Bottom", "drawer_bottom", bx0 + bt - 6, bx1 - bt + 6, by0 + (bt - 6 if not integrated else -6),
                by1 - bt + 6, gz, gz + bbt, "x", material=dmat, group=gid))
    if drill:
        for s, (a, b) in (("Side L", (bx0 + bt - 6, bx0 + bt + 0.01)), ("Side R", (bx1 - bt - 0.01, bx1 - bt + 6))):
            m.part(f"{dn} {s}").cuts.append(Cut("box", (a, by0 - 1, gz), (b, by1 + 1, gz + bbt)))
        for s in (["Box front"] if not integrated else []) + ["Back"]:
            p = m.part(f"{dn} {s}")
            y0, y1 = (p.lo[1] - 0.01, p.lo[1] + 6) if s == "Back" else (p.hi[1] - 6, p.hi[1] + 0.01)
            p.cuts.append(Cut("box", (p.lo[0] - 1, y0, gz), (p.hi[0] + 1, y1, gz + bbt)))
    # box joints: front and back between the sides, dowelled
    m.buy("Dowel, 8 x 35 mm", 4 * (2 if not integrated else 1))
    # slides
    zs = (bz0 + bz1) / 2 if cfg["slide"] == "side" else bz0 - 7
    if models:
        if cfg["slide"] == "side":
            for x0, x1 in ((xL, bx0), (bx1, xR)):
                m.parts.append(fittings.solid(f"{dn} slide", x0 + 0.5, x1 - 0.5, by0, by1 - 5, zs - 22, zs + 22,
                                              "metal", gid))
        else:
            for x0 in (bx0 + 5, bx1 - 35):
                m.parts.append(fittings.solid(f"{dn} slide", x0, x0 + 30, by0, by1 - 5, bz0 - 14, bz0 - 1, "metal", gid))
    if drill and cfg["slide"] == "side":
        n_holes = max(2, int((L - 74) // 64) + 1)
        for s, (x_face, inward) in (("L", (xL, -1)), ("R", (xR, 1))):
            side = m.part(f"{name} Side {s}")
            for k in range(n_holes):
                y = front_in + fittings.SETBACK + k * 64
                side.cuts.append(fittings.hole((x_face, y, zs), (inward, 0, 0), fittings.SCREW_D, fittings.SCREW_DEPTH))
    kind = "full extension" if cfg["slide"] == "side" else "undermount"
    m.buy(f"Drawer slide, {kind}, {L} mm", 1, "pair")
    from .model import Mover
    m.movers.append(Mover(gid, "slide", (0, y_face, 0), L * (1.0 if cfg["slide"] == "side" else 0.9), direction=(0, -1, 0)))
