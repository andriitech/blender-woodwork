"""End panels, fillers and back covers: part of their cabinet, made again with it."""
from . import materials
from .model import board, WoodworkError, board_size


def add(m, c, cfg, spec):
    kind = spec.get("kind", "end")
    side = spec.get("side", "R")
    t = spec.get("thickness") or cfg["T"]
    mat = spec.get("material") or (cfg["front_material"] if kind in ("end", "back") else cfg["material"])
    banded = materials.get(mat).banding
    name = c["name"]
    W, D, H = c["width"], c["depth"], c["height"]
    P = cfg["plinth_height"] if c["plinth"] in ("yes", "base") else 0.0
    z0 = P if (c["plinth"] == "yes" and cfg["plinth_type"] == "casters") else 0.0

    if c["shape"] in ("L-shaped", "diagonal"):
        if kind != "back":
            raise WoodworkError(f"{name}: a corner cabinet takes only a back cover (behind its return)")
        R = c["return_"]
        x0 = W / 2 if c["corner"] == "right" else -W / 2 - t
        m.add(board(f"{name} Back cover", "end_panel", x0, x0 + t, -R / 2, R / 2, z0, H, "z", material=mat,
                    banding="L1 W1" if banded else ""))
        return
    if c["shape"] == "gap":
        raise WoodworkError(f"{name}: an appliance space takes no panels")

    has_fronts = c["doors"] or c["drawers"]
    inset = cfg["fronts"] == "inset"
    y_front = -D / 2 - (cfg["Tf"] if has_fronts and not inset else 0)
    sgn = -1 if side == "L" else 1
    x_out = sgn * W / 2                       # the cabinet's outer face on that side
    tag = "L" if side == "L" else "R"
    if kind == "end":
        if side == "B":
            raise WoodworkError("End panel: Side is Left or Right")
        x0, x1 = sorted((x_out, x_out + sgn * t))
        m.add(board(f"{name} End panel {tag}", "end_panel", x0, x1, y_front, D / 2, z0, H, "z", material=mat,
                    banding="L1 W1" if banded else ""))
    elif kind == "filler":
        if side == "B":
            raise WoodworkError("Filler: Side is Left or Right")
        fw = spec.get("filler_width", 50)
        if fw <= t:
            raise WoodworkError(f"Filler width {fw:g} mm must be more than its thickness ({t:g})")
        zf0 = P if c["plinth"] != "no" else 0.0
        x0, x1 = sorted((x_out, x_out + sgn * fw))
        m.add(board(f"{name} Filler {tag}", "filler", x0, x1, y_front, y_front + t, zf0, H, "z", material=mat,
                    banding="L1" if banded else ""))
        xr0, xr1 = sorted((x_out + sgn * fw, x_out + sgn * (fw - t)))
        m.add(board(f"{name} Filler {tag} return", "filler", xr0, xr1, y_front + t, D / 2, zf0, H, "z", material=cfg["material"]))
    elif kind == "back":
        ends = [p for p in m.parts if p.role == "end_panel"]
        xs = [W / 2, -W / 2] + [p.lo[0] for p in ends] + [p.hi[0] for p in ends]
        m.add(board(f"{name} Back cover", "end_panel", min(xs), max(xs), D / 2, D / 2 + t, z0, H, "z", material=mat,
                    banding="L1 W2" if banded else ""))
    else:
        raise WoodworkError(f"Panel: unknown kind '{kind}'")
