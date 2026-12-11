"""Doors and drawer fronts: flat, Shaker, glass or grooved, with their handles and hinge cups.

A front is built in its own frame: u along its width (x), its face at y = 0 and its back at
y = t, z up. `origin` and `rz` then put that frame into the cabinet.
"""
from .model import Part, Cut, board_size
from . import fittings, materials


def _band(material):
    try:
        return "L2 W2" if materials.get(material).banding else ""
    except KeyError:
        return "L2 W2"


def build(model, name, role, u0, u1, z0, z1, t, cfg, group, origin=(0, 0, 0), rz=0.0, hinge=None,
          handle="pull", wall=False, horizontal_handle=None):
    """Add a front to the model and return its parts. `hinge` is 'left' or 'right' for a door."""
    w, h = u1 - u0, z1 - z0
    mat = cfg["front_material"]
    style = cfg["front_style"]
    fw = cfg["frame_width"]
    grain = "z" if role == "door" else "x"
    band = _band(mat)
    parts = []

    def piece(nm, r, a0, a1, b0, b1, y0, y1, g, material=mat, board=True, finish="", banding=band):
        p = Part(nm, r, (a0, y0, b0), (a1, y1, b1), material=material, board=board, group=group, origin=origin,
                 rz=rz, banding=banding if board else "", finish=finish)
        if board:
            p.size = board_size(p.dims(), g)
        parts.append(p)
        return p

    framed = style in ("shaker", "glass") and w >= 2 * fw + 60 and h >= 2 * fw + 60
    if framed:
        pt = cfg["shaker_panel"] if style == "shaker" else 4.0
        left_name = name if hinge != "right" else f"{name} stile"
        right_name = name if hinge == "right" else f"{name} stile"
        piece(left_name, f"{role}", u0, u0 + fw, z0, z1, 0, t, "z")
        piece(right_name, f"{role}", u1 - fw, u1, z0, z1, 0, t, "z")
        piece(f"{name} rail top", f"{role}_rail", u0 + fw, u1 - fw, z1 - fw, z1, 0, t, "x")
        piece(f"{name} rail bottom", f"{role}_rail", u0 + fw, u1 - fw, z0, z0 + fw, 0, t, "x")
        y0 = (t - pt) / 2
        if style == "shaker":
            piece(f"{name} panel", f"{role}_panel", u0 + fw - 8, u1 - fw + 8, z0 + fw - 8, z1 - fw + 8, y0, y0 + pt, grain,
                  banding="")
        else:
            gl = piece(f"{name} glass", "glass", u0 + fw - 8, u1 - fw + 8, z0 + fw - 8, z1 - fw + 8, y0, y0 + pt, grain,
                       material="Glass", board=False, finish="glass")
            model.buy(f"Glass, 4 mm, {round(gl.dims()[0])} x {round(gl.dims()[2])} mm", 1)
    else:
        main = piece(name, role, u0, u1, z0, z1, 0, t, grain)
        if style in ("vgrooves", "hgrooves"):
            gd = cfg["groove_depth"]
            if role == "door":
                gd = min(gd, t - 14)
            span = w if style == "vgrooves" else h
            n = max(1, round(span / cfg["groove_spacing"]) - 1)
            for i in range(1, n + 1):
                c = (u0 if style == "vgrooves" else z0) + span * i / (n + 1)
                if style == "vgrooves":
                    main.cuts.append(Cut("box", (c - gd, -1, z0 - 1), (c + gd, gd, z1 + 1)))
                else:
                    main.cuts.append(Cut("box", (u0 - 1, -1, c - gd), (u1 + 1, gd, c + gd)))

    models, drill = cfg["hardware_models"], cfg["drill_holes"]
    # hinge cups
    if hinge in ("left", "right"):
        edge, inward = (u0, 1) if hinge == "left" else (u1, -1)
        cuts, hw = fittings.hinge_parts(name, edge, inward, fittings.hinge_zs(z0, z1), t, group, origin, rz, models)
        _route(parts, cuts, drill)
        parts.extend(hw)
        model.buy(f"Hinge, {cfg['hinge_opening']:g} degrees, {cfg['fronts']}", len(cuts))
    # handle
    if handle in ("knob", "pull"):
        horizontal = role != "door" if horizontal_handle is None else horizontal_handle
        u, v = _handle_at(role, u0, u1, z0, z1, hinge, cfg, wall, framed, fw)
        cuts, hw = fittings.handle(handle, name, u, v, t, horizontal, cfg["pull_spacing"], cfg["handle_finish"],
                                   group, origin, rz, models)
        _route(parts, cuts, drill)
        parts.extend(hw)
        model.buy("Knob" if handle == "knob" else f"Bar pull, {cfg['pull_spacing']:g} mm centres", 1)
    elif handle == "groove":
        top = _grip_top(role, cfg, wall)
        edge_v = z1 if top else z0
        target = parts[0] if not framed else next(p for p in parts if p.name.endswith("rail top" if top else "rail bottom"))
        if drill:
            target.cuts.append(fittings.finger_groove(u0, u1, edge_v, top, t))
    for p in parts:
        model.parts.append(p)
    return parts


def _grip_top(role, cfg, wall):
    pos = cfg["handle_position"]
    if pos == "auto":
        return not wall
    return pos in ("top", "middle")


def _handle_at(role, u0, u1, z0, z1, hinge, cfg, wall, framed, fw):
    pos = cfg["handle_position"]
    span = cfg["pull_spacing"]
    if role == "door":
        inset = fw / 2 if framed else 40
        if hinge == "right":
            u = u0 + inset
        elif hinge == "left":
            u = u1 - inset
        else:
            u = (u0 + u1) / 2
        if pos == "auto":
            pos = "bottom" if wall else "top"
        if pos == "top":
            v = z1 - 60 - span / 2
        elif pos == "bottom":
            v = z0 + 60 + span / 2
        else:
            v = (z0 + z1) / 2
        return u, max(min(v, z1 - 40), z0 + 40)
    u = (u0 + u1) / 2
    if framed:
        return u, (z1 - fw / 2) if pos != "bottom" else (z0 + fw / 2)
    if pos == "top":
        return u, z1 - 40
    if pos == "bottom":
        return u, z0 + 40
    return u, (z0 + z1) / 2


def _route(parts, cuts, drill):
    """Each cut goes into the board that holds its point (a Shaker stile, a rail)."""
    if not drill:
        return
    boards = [p for p in parts if p.board]
    for c in cuts:
        x, z = (c.a[0] + c.b[0]) / 2, (c.a[2] + c.b[2]) / 2
        owner = next((p for p in boards if p.lo[0] - 0.01 <= x <= p.hi[0] + 0.01 and p.lo[2] - 0.01 <= z <= p.hi[2] + 0.01
                      and p.role != "door_panel"), None) or next(
            (p for p in boards if p.lo[0] <= x <= p.hi[0] and p.lo[2] <= z <= p.hi[2]), None)
        if owner is not None:
            owner.cuts.append(c)
