"""Shop drawings: an A3 landscape sheet per cabinet as SVG, with the front view and the right
view beside it, an iso view, the overall sizes, the boards grouped by size, and a title block.
Doors and drawers are drawn closed. Views are filled polygons painted back to front.
"""
import math
from collections import OrderedDict

from . import materials
from .cutlist import _e

A3 = (420, 297)
SCALES = (1, 2, 4, 5, 8, 10, 15, 20, 25, 50)


def _faces(p):
    """The faces of a part as lists of 3D points (cabinet frame)."""
    if p.poly:
        n = len(p.poly)
        c = p.corners()
        bot, top = c[:n], c[n:]
        faces = [bot, top]
        for i in range(n):
            j = (i + 1) % n
            faces.append([bot[i], bot[j], top[j], top[i]])
        return faces
    (x0, y0, z0), (x1, y1, z1) = p.lo, p.hi
    v = [p.place(q) for q in ((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
                              (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1))]
    idx = [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (1, 2, 6, 5), (3, 0, 4, 7)]
    return [[v[i] for i in f] for f in idx]


def _color(p):
    if p.finish == "glass" or p.material == "Glass":
        return "#D8EAF0"
    if not p.board:
        return {"brass": "#C9A46A", "black": "#333333", "rubber": "#444444"}.get(p.finish, "#B9BDC1")
    try:
        return materials.get(p.material).color
    except KeyError:
        return "#DDDDDD"


def _shade(hexc, k):
    h = hexc.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(c * k))) for c in (r, g, b))


VIEWS = {
    # name: (project(x, y, z) -> (u, v, depth)), face light
    "front": lambda x, y, z: (x, z, -y),
    "right": lambda x, y, z: (y, z, x),
    "top": lambda x, y, z: (x, -y, z),
    # seen from the front right, above: depth grows toward the viewer
    "iso": lambda x, y, z: ((x + y) * 0.7071, z * 0.8165 + (y - x) * 0.4082, x - y + z),
    # from the front left, to look into a right-hand corner
    "iso_left": lambda x, y, z: ((x - y) * 0.7071, z * 0.8165 + (x + y) * 0.4082, -x - y + z),
}


def _project(parts, view):
    f = VIEWS[view]
    polys = []
    for p in parts:
        col = _color(p)
        for face in _faces(p):
            pts = [f(*q) for q in face]
            depth = sum(q[2] for q in pts) / len(pts)
            # light from the face's normal in 3D
            (ax, ay, az), (bx, by, bz), (cx, cy, cz) = face[0], face[1], face[2]
            ux, uy, uz = bx - ax, by - ay, bz - az
            vx, vy, vz = cx - ax, cy - ay, cz - az
            nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
            ln = math.sqrt(nx * nx + ny * ny + nz * nz) or 1
            light = abs(nz / ln) * 1.0 + abs(nx / ln) * 0.86 + abs(ny / ln) * 0.93
            polys.append((depth, [(q[0], q[1]) for q in pts], _shade(col, min(1.05, 0.62 + 0.38 * light / 1.0))))
    polys.sort(key=lambda t: t[0])
    return polys


def _bounds(polys):
    us = [u for _, pts, _ in polys for u, _v in pts]
    vs = [v for _, pts, _ in polys for _u, v in pts]
    return min(us), max(us), min(vs), max(vs)


def _scale_for(w, h, box_w, box_h):
    for s in SCALES:
        if w / s <= box_w and h / s <= box_h:
            return s
    return SCALES[-1]


def _draw(polys, x, y, w, h, scale=None):
    """Polys into the box (x, y, w, h) of the sheet (mm, y down). Returns (svg, scale, mapper)."""
    u0, u1, v0, v1 = _bounds(polys)
    s = scale or _scale_for(u1 - u0, v1 - v0, w, h)
    ox = x + (w - (u1 - u0) / s) / 2
    oy = y + (h - (v1 - v0) / s) / 2

    def M(u, v):
        return ox + (u - u0) / s, oy + (v1 - v) / s

    out = []
    for _, pts, col in polys:
        d = " ".join(f"{a:.2f},{b:.2f}" for a, b in (M(u, v) for u, v in pts))
        out.append(f"<polygon points='{d}' fill='{col}' stroke='#3a3a3a' stroke-width='0.12' stroke-linejoin='round'/>")
    return "".join(out), s, M


def _dim(a, b, off, text, vertical=False):
    """A dimension line between sheet points a and b, `off` mm out."""
    (ax, ay), (bx, by) = a, b
    if vertical:
        x = ax + off
        return (f"<g stroke='#c22' stroke-width='0.18' fill='#c22'><line x1='{x:.2f}' y1='{ay:.2f}' x2='{x:.2f}' y2='{by:.2f}'/>"
                f"<line x1='{ax:.2f}' y1='{ay:.2f}' x2='{x + 1.5 * (1 if off > 0 else -1):.2f}' y2='{ay:.2f}' stroke-width='0.1'/>"
                f"<line x1='{bx:.2f}' y1='{by:.2f}' x2='{x + 1.5 * (1 if off > 0 else -1):.2f}' y2='{by:.2f}' stroke-width='0.1'/>"
                f"<text x='{x + (2.2 if off > 0 else -2.2):.2f}' y='{(ay + by) / 2:.2f}' font-size='3' stroke='none' "
                f"text-anchor='middle' transform='rotate(-90 {x + (2.2 if off > 0 else -2.2):.2f} {(ay + by) / 2:.2f})'>{text}</text></g>")
    y = ay + off
    return (f"<g stroke='#c22' stroke-width='0.18' fill='#c22'><line x1='{ax:.2f}' y1='{y:.2f}' x2='{bx:.2f}' y2='{y:.2f}'/>"
            f"<line x1='{ax:.2f}' y1='{ay:.2f}' x2='{ax:.2f}' y2='{y + 1.5:.2f}' stroke-width='0.1'/>"
            f"<line x1='{bx:.2f}' y1='{by:.2f}' x2='{bx:.2f}' y2='{y + 1.5:.2f}' stroke-width='0.1'/>"
            f"<text x='{(ax + bx) / 2:.2f}' y='{y + 4:.2f}' font-size='3' stroke='none' text-anchor='middle'>{text}</text></g>")


def sheet(model, title=None, project="Woodwork", drilling=0):
    """The A3 SVG for one cabinet model. `drilling`: how many drilling sheets go with it."""
    parts = [p for p in model.parts]
    boards = [p for p in parts if p.board]
    W, H = A3
    out = [f"<svg xmlns='http://www.w3.org/2000/svg' width='{W}mm' height='{H}mm' viewBox='0 0 {W} {H}' "
           "font-family='Helvetica,Arial,sans-serif'>",
           f"<rect x='0' y='0' width='{W}' height='{H}' fill='white'/>",
           f"<rect x='8' y='8' width='{W - 16}' height='{H - 16}' fill='none' stroke='#222' stroke-width='0.5'/>"]
    # front and right views on the left 60 % of the sheet, sharing one scale
    fp, rp = _project(parts, "front"), _project(parts, "right")
    fu0, fu1, fv0, fv1 = _bounds(fp)
    ru0, ru1, rv0, rv1 = _bounds(rp)
    area_w, area_h = 245, 200
    s = _scale_for(fu1 - fu0 + ru1 - ru0 + 150, max(fv1 - fv0, rv1 - rv0) + 120, area_w, area_h)
    fw = (fu1 - fu0) / s
    rw = (ru1 - ru0) / s
    gap = (area_w - fw - rw) / 3
    svg_f, _, Mf = _draw(fp, 14 + gap, 30, fw, area_h, s)
    svg_r, _, Mr = _draw(rp, 14 + 2 * gap + fw, 30, rw, area_h, s)
    out += [svg_f, svg_r]
    corner = model.kind == "corner"
    if not corner:
        sides = [p for p in boards if p.role in ("side", "end_panel", "back", "plinth") or p.name.endswith(" Back cover")]
        xs = [c[0] for p in (sides or boards) for c in p.corners()]
        zs = [c[2] for p in boards for c in p.corners()]
        ys = [c[1] for p in (sides or boards) for c in p.corners()]
        x0, x1, z0, z1 = min(xs), max(xs), min(zs), max(zs)
        a, b = Mf(x0, z0), Mf(x1, z0)
        out.append(_dim(a, b, 8, f"{x1 - x0:.0f}"))
        a, b = Mf(x1, z1), Mf(x1, z0)
        out.append(_dim(a, b, 8, f"{z1 - z0:.0f}", vertical=True))
        a, b = Mr(min(ys), z0), Mr(max(ys), z0)
        out.append(_dim(a, b, 8, f"{max(ys) - min(ys):.0f}"))
    out.append(f"<text x='{14 + gap}' y='26' font-size='3.5'>Front</text>")
    out.append(f"<text x='{14 + 2 * gap + fw}' y='26' font-size='3.5'>Right</text>")
    out.append(f"<text x='14' y='{H - 14}' font-size='3'>Scale 1:{s}</text>")
    # iso view, right, under the board list
    ip = _project(parts, "iso_left" if model.corner == "right" else "iso")
    svg_i, si, _ = _draw(ip, 268, 130, 140, 112)
    out.append(svg_i)
    out.append(f"<text x='270' y='{H - 52}' font-size='3'>Iso 1:{si}</text>")
    # boards grouped by size
    rows = OrderedDict()
    for p in boards:
        key = (p.name.replace(model.name + " ", "", 1).rstrip("0123456789. ").rstrip(), p.size, p.material)
        rows.setdefault((p.size, p.material), []).append(p.name.replace(model.name + " ", "", 1))
    y = 18
    out.append("<g font-size='2.6'>")
    out.append(f"<text x='268' y='{y}' font-size='3.4' font-weight='bold'>Boards</text>")
    y += 5
    room = 120
    lines = sorted(rows.items(), key=lambda kv: (-(kv[0][0] or (0,))[0]))
    for i, ((size, mat), names) in enumerate(lines):
        if y > room:
            out.append(f"<text x='268' y='{y}'>... {len(lines) - i} more: see the cut list</text>")
            break
        label = ", ".join(names)
        if len(label) > 46:
            label = label[:44] + "…"
        out.append(f"<text x='268' y='{y}'>{len(names)} x  {size[0]:g} x {size[1]:g} x {size[2]:g}  {_e(mat)}</text>")
        out.append(f"<text x='272' y='{y + 2.8}' fill='#666'>{_e(label)}</text>")
        y += 6.2
    out.append("</g>")
    # title block
    tb_y = H - 40
    out.append(f"<rect x='268' y='{tb_y}' width='{W - 276}' height='32' fill='none' stroke='#222' stroke-width='0.35'/>")
    out.append(f"<text x='272' y='{tb_y + 9}' font-size='6' font-weight='bold'>{_e(title or model.name)}</text>")
    W_, D_, H_ = model.size
    if model.kind == "corner":
        dims = f"{W_:g} x {D_:g} (return) x {H_:g} mm"
    else:
        dims = f"{W_:g} W x {H_:g} H x {D_:g} D mm"
    out.append(f"<text x='272' y='{tb_y + 16}' font-size='3.2'>{dims}</text>")
    more = f" Holes: {drilling} drilling sheet{'s' if drilling > 1 else ''}." if drilling else ""
    out.append(f"<text x='272' y='{tb_y + 22}' font-size='3.2'>{len(boards)} boards. All sizes in mm.{more}</text>")
    out.append(f"<text x='272' y='{tb_y + 28}' font-size='2.6' fill='#666'>{_e(project)} · Woodwork for Blender</text>")
    out.append("</svg>")
    return "".join(out)


# ---------------------------------------------------------------- drilling sheets
# Each drilled board drawn face-on, seen from the face its blind holes go into, with every hole
# and groove placed by ordinate dimensions from the drawn bottom-left corner.

AXES = "xyz"
EPS = 0.05


def _hull(pts):
    pts = sorted(set((round(a, 3), round(b, 3)) for a, b in pts))
    if len(pts) < 3:
        return pts

    def half(seq):
        out = []
        for p in seq:
            while len(out) >= 2 and ((out[-1][0] - out[-2][0]) * (p[1] - out[-2][1])
                                     - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0])) <= 0:
                out.pop()
            out.append(p)
        return out

    lo, hi = half(pts), half(reversed(pts))
    return lo[:-1] + hi[:-1]


def _local_corners(p):
    if p.poly:
        from .model import _unflat
        return [_unflat(p.axis, u, v, s) for s in p.span for u, v in p.poly]
    (x0, y0, z0), (x1, y1, z1) = p.lo, p.hi
    return [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]


class _View:
    """Looking at a board's face along its thickness axis, from side s (+1: from the max face)."""

    def __init__(self, p, s):
        cs = _local_corners(p)
        self.lo = [min(c[i] for c in cs) for i in range(3)]
        self.hi = [max(c[i] for c in cs) for i in range(3)]
        dims = [self.hi[i] - self.lo[i] for i in range(3)]
        self.t = AXES.index(p.axis) if p.poly else min(range(3), key=lambda i: dims[i])
        self.s = s
        f = [0, 0, 0]
        f[self.t] = -s
        up = [0, 0, 1] if self.t != 2 else [0, 1, 0]
        self.right = [f[1] * up[2] - f[2] * up[1], f[2] * up[0] - f[0] * up[2], f[0] * up[1] - f[1] * up[0]]
        self.up = up
        self.face = self.hi[self.t] if s > 0 else self.lo[self.t]
        us = [self._dot(c, self.right) for c in cs]
        vs = [self._dot(c, self.up) for c in cs]
        self.u0, self.v0 = min(us), min(vs)
        self.W, self.H = max(us) - self.u0, max(vs) - self.v0
        if p.poly and AXES.index(p.axis) == self.t:
            from .model import _unflat
            ring = [_unflat(p.axis, u, v, p.span[0]) for u, v in p.poly]
            self.outline = [self.uv(c) for c in ring]
        else:
            self.outline = _hull([self.uv(c) for c in cs])
        self.T = dims[self.t]

    @staticmethod
    def _dot(a, b):
        return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]

    def uv(self, q):
        return self._dot(q, self.right) - self.u0, self._dot(q, self.up) - self.v0

    def paper_axis(self, k):
        """'u' or 'v' for a part axis in the face plane."""
        return "u" if self.right[k] else "v"

    def depth_from_face(self, q_t):
        return (self.face - q_t) * self.s


def _features(p, view):
    """Holes and pockets of a board in the view's paper coordinates."""
    lo, hi, t = view.lo, view.hi, view.t
    holes, pockets = [], []
    for c in p.cuts:
        if c.kind == "cyl":
            a, b = c.a, c.b
            ax = [b[i] - a[i] for i in range(3)]
            k = max(range(3), key=lambda i: abs(ax[i]))
            r0, r1 = min(a[k], b[k]), max(a[k], b[k])
            g0, g1 = max(r0, lo[k]), min(r1, hi[k])
            if g1 - g0 < EPS:
                continue
            depth = g1 - g0
            through = depth >= (hi[k] - lo[k]) - EPS
            enters_hi = r1 >= hi[k] - EPS
            mid = [(a[i] + b[i]) / 2 for i in range(3)]
            if k == t:
                u, v = view.uv(mid)
                far = (not through) and ((enters_hi and view.s < 0) or (not enters_hi and view.s > 0))
                holes.append(dict(kind="face", u=u, v=v, d=c.d, depth=depth, through=through, far=far))
            else:
                ent = list(mid)
                ent[k] = hi[k] if enters_hi else lo[k]
                eu, ev = view.uv(ent)
                inn = list(mid)
                inn[k] = g0 if enters_hi else g1
                iu, iv = view.uv(inn)
                off = view.depth_from_face(mid[t])
                holes.append(dict(kind="edge", u=eu, v=ev, iu=iu, iv=iv, d=c.d, depth=depth, through=through,
                                  along=view.paper_axis(k), off=off))
        else:
            a = [max(min(c.a[i], c.b[i]), lo[i]) for i in range(3)]
            b = [min(max(c.a[i], c.b[i]), hi[i]) for i in range(3)]
            if any(b[i] - a[i] < EPS for i in range(3)):
                continue
            us = [view.uv(q)[0] for q in (a, b)]
            vs = [view.uv(q)[1] for q in (a, b)]
            d0, d1 = sorted(view.depth_from_face(q) for q in (a[t], b[t]))
            if d1 - d0 >= view.T - EPS:
                where, depth = "through", view.T
            elif d0 < EPS:
                where, depth = "face", d1
            elif d1 > view.T - EPS:
                where, depth = "far", view.T - d0
            else:
                where, depth = "inside", d1 - d0
            pockets.append(dict(u0=min(us), u1=max(us), v0=min(vs), v1=max(vs), depth=depth, where=where))
    return holes, pockets


def _blind_side(p, t):
    """+1 if most blind face features go in from the max face, else -1."""
    lo = min(c[t] for c in _local_corners(p))
    hi = max(c[t] for c in _local_corners(p))
    score = 0
    for c in p.cuts:
        if c.kind == "cyl":
            k = max(range(3), key=lambda i: abs(c.b[i] - c.a[i]))
            if k != t:
                continue
            r0, r1 = min(c.a[t], c.b[t]), max(c.a[t], c.b[t])
            if r0 <= lo + EPS and r1 >= hi - EPS:
                continue                                    # through: either face
            score += 1 if r1 >= hi - EPS else -1
        else:
            r0, r1 = min(c.a[t], c.b[t]), max(c.a[t], c.b[t])
            if r0 <= lo + EPS and r1 >= hi - EPS:
                continue
            if r1 >= hi - EPS:
                score += 2
            elif r0 <= lo + EPS:
                score -= 2
    if score:
        return 1 if score > 0 else -1
    return -1 if t == 1 else 1                              # no blind holes: fronts from the front, else max face


def _face_name(p, view, model):
    n = [0, 0, 0]
    n[view.t] = view.s
    c, s_ = math.cos(p.rz), math.sin(p.rz)
    nx, ny, nz = c * n[0] - s_ * n[1], s_ * n[0] + c * n[1], n[2]
    if abs(nz) > 0.5:
        return "seen from above" if nz > 0 else "seen from below"
    cx = sum(q[0] for q in p.corners()) / len(p.corners())
    cy = sum(q[1] for q in p.corners()) / len(p.corners())
    inside = nx * cx + ny * cy < 0
    if p.role in ("door", "drawer_front", "door_rail", "door_panel", "drawer_front_rail", "drawer_front_panel"):
        return "seen from the back" if ny > 0.5 else "seen from the front"
    return "inside face" if inside else "outside face"


def _signature(view, holes, pockets, mirror=False):
    def U(u):
        return round(view.W - u if mirror else u, 1)
    hs = tuple(sorted((h["kind"], U(h["u"]), round(h["v"], 1), round(h["d"], 1), round(h["depth"], 1), h.get("far", False))
                      for h in holes))
    ps = tuple(sorted((round(min(U(q["u0"]), U(q["u1"])), 1), round(max(U(q["u0"]), U(q["u1"])), 1),
                       round(q["v0"], 1), round(q["v1"], 1), round(q["depth"], 1), q["where"]) for q in pockets))
    return (round(view.W, 1), round(view.H, 1), round(view.T, 1), hs, ps)


def _hole_label(h, T):
    if h["kind"] == "face":
        txt = f"Ø{h['d']:g} " + ("through" if h["through"] else f"x {h['depth']:g} deep")
        return txt + (", from the far face" if h.get("far") else "")
    txt = f"Ø{h['d']:g} x {h['depth']:g} deep in the edge"
    mid = abs(h["off"] - T / 2) < 0.6
    return txt + (", centred" if mid else f", {h['off']:g} from this face")


def _pocket_label(q):
    w, l_ = sorted((q["u1"] - q["u0"], q["v1"] - q["v0"]))
    if q["where"] == "through":
        return f"Cut-out {l_:g} x {w:g}"
    side = {"face": "", "far": " in the far face", "inside": " inside"}[q["where"]]
    return f"Groove {w:g} wide x {q['depth']:g} deep{side}"


def _ticks(vals, base, a0, scale_map, horizontal):
    """Ordinate ticks and labels along one edge; labels stagger into rows when crowded."""
    out, rows = [], []
    for val in sorted(vals):
        p = scale_map(val)
        row = 0
        while row < len(rows) and abs(p - rows[row]) < 2.6:
            row += 1
        if row == len(rows):
            rows.append(-1e9)
        rows[row] = p
        lab = f"{val:g}"
        if horizontal:
            y = base + 1.6 + row * 7.5
            out.append(f"<line x1='{p:.2f}' y1='{a0:.2f}' x2='{p:.2f}' y2='{y - 0.4:.2f}' stroke='#c22' stroke-width='0.1'/>")
            out.append(f"<text x='{p + 0.8:.2f}' y='{y:.2f}' font-size='2.1' fill='#c22' text-anchor='end' "
                       f"transform='rotate(-90 {p + 0.8:.2f} {y:.2f})'>{lab}</text>")
        else:
            x = base - 1.6 - row * 7.5
            out.append(f"<line x1='{a0:.2f}' y1='{p:.2f}' x2='{x + 0.4:.2f}' y2='{p:.2f}' stroke='#c22' stroke-width='0.1'/>")
            out.append(f"<text x='{x:.2f}' y='{p + 0.75:.2f}' font-size='2.1' fill='#c22' text-anchor='end'>{lab}</text>")
    return "".join(out), len(rows)


def _board_cell(entry, x, y, w, h, s=None):
    """One drilled board at (x, y) in a column w wide and up to h tall, at scale 1:s (fitted when
    None). Returns (svg, height used)."""
    p, view, holes, pockets, names, mirrored = (entry[k] for k in ("part", "view", "holes", "pockets", "names", "mirrored"))
    out = []
    head = ", ".join(names)
    if mirrored:
        head += f" ({', '.join(mirrored)}: mirror image)"
    n = len(names) + len(mirrored)
    out.append(f"<text x='{x}' y='{y + 4}' font-size='3.2' font-weight='bold'>{n} x {_e(head)}</text>")
    sub = f"{view.H:g} x {view.W:g} x {view.T:g} {p.material} · {entry['face']}"
    # drawing box: labels to the left, ordinates and the table below
    bx, by, bw, bh = x + 28, y + 18, w - 36, h - 62
    s = s or _scale_for(view.W, view.H, bw, bh)
    ox, oy = bx + (bw - view.W / s) / 2, by

    def M(u, v):
        return ox + u / s, oy + (view.H - v) / s

    out.append(f"<text x='{x}' y='{y + 8.5}' font-size='2.5' fill='#555'>{_e(sub)} · 1:{s}</text>")
    pts = " ".join(f"{a:.2f},{b:.2f}" for a, b in (M(u, v) for u, v in view.outline))
    out.append(f"<polygon points='{pts}' fill='{_shade(_color(p), 1.08)}' stroke='#222' stroke-width='0.3'/>")
    # pockets, then holes
    for q in pockets:
        (ax_, ay_), (bx_, by_) = M(q["u0"], q["v1"]), M(q["u1"], q["v0"])
        dash = "" if q["where"] in ("face", "through") else " stroke-dasharray='1 0.7'"
        fill = "white" if q["where"] == "through" else "#9aa7b0"
        out.append(f"<rect x='{ax_:.2f}' y='{ay_:.2f}' width='{max(bx_ - ax_, 0.3):.2f}' height='{max(by_ - ay_, 0.3):.2f}' "
                   f"fill='{fill}' fill-opacity='0.55' stroke='#334' stroke-width='0.15'{dash}/>")
    groups = OrderedDict()
    for hl in holes:
        groups.setdefault(_hole_label(hl, view.T), []).append(hl)
    for q in pockets:
        groups.setdefault(_pocket_label(q), [])
    letters = {}
    for i, lab in enumerate(groups):
        letters[lab] = "ABCDEFGHJKLMNPQRSTUVWXYZ"[i % 24]
    for lab, hs in groups.items():
        L = letters[lab]
        for hl in hs:
            r = max(hl["d"] / 2 / s, 0.45)
            if hl["kind"] == "face":
                cx, cy = M(hl["u"], hl["v"])
                dash = " stroke-dasharray='0.6 0.4'" if hl.get("far") else ""
                out.append(f"<circle cx='{cx:.2f}' cy='{cy:.2f}' r='{r:.2f}' fill='{'none' if hl.get('far') else 'white'}' "
                           f"stroke='#111' stroke-width='0.18'{dash}/>")
                if hl["through"]:
                    out.append(f"<path d='M{cx - r:.2f},{cy:.2f}H{cx + r:.2f}M{cx:.2f},{cy - r:.2f}V{cy + r:.2f}' "
                               "stroke='#111' stroke-width='0.12'/>")
                lx, ly = cx + r + 0.3, cy - r - 0.2
            else:
                (ex, ey), (ix, iy) = M(hl["u"], hl["v"]), M(hl["iu"], hl["iv"])
                if hl["along"] == "u":
                    rx, ry, rw, rh = min(ex, ix), ey - r, abs(ix - ex), 2 * r
                else:
                    rx, ry, rw, rh = ex - r, min(ey, iy), 2 * r, abs(iy - ey)
                out.append(f"<rect x='{rx:.2f}' y='{ry:.2f}' width='{max(rw, 0.3):.2f}' height='{max(rh, 0.3):.2f}' "
                           "fill='none' stroke='#111' stroke-width='0.15' stroke-dasharray='0.6 0.4'/>")
                lx, ly = (ix + 0.4, iy - r - 0.2) if hl["along"] == "u" else (ex + r + 0.3, iy + 1.6 if iy > ey else iy - 0.3)
            out.append(f"<text x='{lx:.2f}' y='{ly:.2f}' font-size='1.7' fill='#036'>{L}</text>")
    for q in pockets:
        cx, cy = M((q["u0"] + q["u1"]) / 2, (q["v0"] + q["v1"]) / 2)
        out.append(f"<text x='{cx + 0.5:.2f}' y='{cy - 0.5:.2f}' font-size='1.7' fill='#036'>{letters[_pocket_label(q)]}</text>")
    # ordinates from the bottom-left corner
    us, vs = set(), set()
    for hl in holes:
        if hl["kind"] == "face":
            us.add(round(hl["u"], 1))
            vs.add(round(hl["v"], 1))
        elif hl["along"] == "u":
            vs.add(round(hl["v"], 1))
        else:
            us.add(round(hl["u"], 1))
    for q in pockets:
        for key, bag, full in (("u0", us, view.W), ("u1", us, view.W), ("v0", vs, view.H), ("v1", vs, view.H)):
            val = round(q[key], 1)
            if EPS < val < full - EPS:
                bag.add(val)
    us = {v for v in us if -EPS < v < view.W + EPS}
    vs = {v for v in vs if -EPS < v < view.H + EPS}
    x0p, y0p = M(0, 0)
    x1p, y1p = M(view.W, view.H)
    out.append(f"<circle cx='{x0p:.2f}' cy='{y0p:.2f}' r='0.8' fill='#c22'/>")
    out.append(f"<text x='{x0p - 1.4:.2f}' y='{y0p + 3:.2f}' font-size='2.1' fill='#c22' text-anchor='end'>0</text>")
    svg_u, rows_u = _ticks(us, y0p, y0p, lambda val: M(val, 0)[0], True)
    svg_v, _rows_v = _ticks(vs, x0p, x0p, lambda val: M(0, val)[1], False)
    out += [svg_u, svg_v]
    # overall sizes: width over the top, height down the right
    ly = y1p - 4
    out.append(f"<g stroke='#c22' stroke-width='0.18' fill='#c22'><line x1='{x0p:.2f}' y1='{ly:.2f}' x2='{x1p:.2f}' y2='{ly:.2f}'/>"
               f"<line x1='{x0p:.2f}' y1='{ly - 1.2:.2f}' x2='{x0p:.2f}' y2='{y1p:.2f}' stroke-width='0.1'/>"
               f"<line x1='{x1p:.2f}' y1='{ly - 1.2:.2f}' x2='{x1p:.2f}' y2='{y1p:.2f}' stroke-width='0.1'/>"
               f"<text x='{(x0p + x1p) / 2:.2f}' y='{ly - 1:.2f}' font-size='3' stroke='none' text-anchor='middle'>{view.W:g}</text></g>")
    out.append(_dim((x1p, y1p), (x1p, y0p), 4, f"{view.H:g}", vertical=True))
    # hole table, two columns under the drawing
    ty0 = y0p + 3 + rows_u * 7.5 + 4
    col_w = (w - 8) / 2
    out.append("<g font-size='2.4'>")
    for i, (lab, hs) in enumerate(groups.items()):
        tx, ty = x + 4 + (i % 2) * col_w, ty0 + (i // 2) * 3.6
        cnt = f"{len(hs)} x " if hs else ""
        out.append(f"<text x='{tx:.2f}' y='{ty:.2f}' fill='#036' font-weight='bold'>{letters[lab]}</text>")
        out.append(f"<text x='{tx + 3.5:.2f}' y='{ty:.2f}'>{_e(cnt + lab)}</text>")
    out.append("</g>")
    used = ty0 + ((len(groups) + 1) // 2) * 3.6 + 5 - y
    return "".join(out), used


def drilling(model, title=None, project="Woodwork"):
    """A3 drilling sheets for one cabinet: every board with holes or grooves, in two
    columns a sheet.
    Returns a list of SVG strings (empty when nothing is drilled)."""
    entries, by_sig = [], {}
    for p in model.parts:
        if not p.board or not p.cuts:
            continue
        probe = _View(p, 1)
        view = _View(p, _blind_side(p, probe.t))
        holes, pockets = _features(p, view)
        if not holes and not pockets:
            continue
        sig = _signature(view, holes, pockets)
        short = p.name.replace(model.name + " ", "", 1)
        key = (p.material, sig)
        if key in by_sig:
            by_sig[key]["names"].append(short)
            continue
        mkey = (p.material, _signature(view, holes, pockets, mirror=True))
        if mkey in by_sig and mkey != key:
            by_sig[mkey]["mirrored"].append(short)
            continue
        e = dict(part=p, view=view, holes=holes, pockets=pockets, names=[short], mirrored=[],
                 face=_face_name(p, view, model))
        by_sig[key] = e
        entries.append(e)
    W, H = A3
    cw, ch = (W - 28) / 2, H - 58
    # pack boards top to bottom in two columns a sheet; never drawn larger than 1:4
    placed, col, cur = [], 0, 0.0
    for e in entries:
        s_ = max(4, _scale_for(e["view"].W, e["view"].H, cw - 40, ch - 62))
        _svg, used = _board_cell(e, 0, 0, cw - 4, ch, s_)
        if cur and cur + used > ch:
            col, cur = col + 1, 0.0
        placed.append((col // 2, col % 2, cur, e, s_))
        cur += used + 4
    n_pages = (placed[-1][0] + 1) if placed else 0
    pages = []
    for k in range(n_pages):
        out = [f"<svg xmlns='http://www.w3.org/2000/svg' width='{W}mm' height='{H}mm' viewBox='0 0 {W} {H}' "
               "font-family='Helvetica,Arial,sans-serif'>",
               f"<rect x='0' y='0' width='{W}' height='{H}' fill='white'/>",
               f"<rect x='8' y='8' width='{W - 16}' height='{H - 16}' fill='none' stroke='#222' stroke-width='0.5'/>",
               f"<line x1='{W / 2}' y1='12' x2='{W / 2}' y2='{H - 46}' stroke='#ccc' stroke-width='0.2'/>"]
        for page, c, yy, e, s_ in placed:
            if page == k:
                if yy:
                    out.append(f"<line x1='{14 + c * cw:.2f}' y1='{10 + yy:.2f}' x2='{10 + (c + 1) * cw:.2f}' y2='{10 + yy:.2f}' "
                               "stroke='#ddd' stroke-width='0.2'/>")
                out.append(_board_cell(e, 14 + c * cw, 12 + yy, cw - 4, ch, s_)[0])
        tb_y = H - 40
        out.append(f"<rect x='268' y='{tb_y}' width='{W - 276}' height='32' fill='none' stroke='#222' stroke-width='0.35'/>")
        out.append(f"<text x='272' y='{tb_y + 9}' font-size='6' font-weight='bold'>{_e(title or model.name)}: drilling</text>")
        out.append(f"<text x='272' y='{tb_y + 16}' font-size='3.2'>Sheet {k + 1} of {n_pages}. All sizes in mm.</text>")
        out.append(f"<text x='272' y='{tb_y + 22}' font-size='2.6'>Positions from the red dot, the board's bottom-left</text>")
        out.append(f"<text x='272' y='{tb_y + 25.5}' font-size='2.6'>corner as drawn, to the hole or groove centre / edge.</text>")
        out.append(f"<text x='272' y='{tb_y + 30}' font-size='2.4' fill='#666'>{_e(project)} · Woodwork for Blender</text>")
        out.append("<g font-size='2.4' fill='#444'>"
                   "<text x='14' y='262'>Legend</text>"
                   "<circle cx='16' cy='267' r='1.2' fill='white' stroke='#111' stroke-width='0.18'/>"
                   "<text x='19' y='268'>blind hole, drilled into the face shown</text>"
                   "<circle cx='16' cy='273' r='1.2' fill='white' stroke='#111' stroke-width='0.18'/>"
                   "<path d='M14.8,273H17.2M16,271.8V274.2' stroke='#111' stroke-width='0.12'/>"
                   "<text x='19' y='274'>through hole</text>"
                   "<circle cx='16' cy='279' r='1.2' fill='none' stroke='#111' stroke-width='0.18' stroke-dasharray='0.6 0.4'/>"
                   "<text x='19' y='280'>blind hole from the far face</text>"
                   "<rect x='90' y='265.5' width='5' height='2.4' fill='none' stroke='#111' stroke-width='0.15' stroke-dasharray='0.6 0.4'/>"
                   "<text x='97' y='268'>hole in the edge (hidden), drilled from the edge it touches</text>"
                   "<rect x='90' y='271.5' width='5' height='2.4' fill='#9aa7b0' fill-opacity='0.55' stroke='#334' stroke-width='0.15'/>"
                   "<text x='97' y='274'>groove or rabbet in the face shown (dashed: far face)</text>"
                   "<text x='90' y='280'>Mirror image: the same board with the pattern flipped left to right.</text>"
                   "</g>")
        out.append("</svg>")
        pages.append("".join(out))
    return pages
