"""Hardware sizes (common practice: the 32 mm system, 35 mm hinge cups, 12.7 mm slides), holes,
and the simple display models of hinges, slides, handles, legs and casters.
"""
import math

from .model import Cut, Part

CUP_D, CUP_DEPTH, CUP_INSET = 35.0, 13.0, 22.5
SCREW_D, SCREW_DEPTH = 5.0, 10.0
SETBACK, PITCH = 37.0, 32.0
SLIDE_T, SLIDE_H = 12.7, 45.0
UNDERMOUNT_PLAY = 21.0          # each side, Blum-style: the box is 42 mm narrower than the opening
SLIDE_LENGTHS = (250, 300, 350, 400, 450, 500, 550, 600)
PIN_D, PIN_DEPTH = 5.0, 10.0
BOX_SCREW_D = 3.0


def hinge_count(height):
    if height <= 900:
        return 2
    if height <= 1600:
        return 3
    if height <= 2000:
        return 4
    return 5


def hinge_zs(z0, z1):
    """Hinge cup heights on a door from z0 to z1: about 100 mm from the ends, the rest between."""
    n = hinge_count(z1 - z0)
    a, b = z0 + 100, z1 - 100
    if b <= a:
        return [(z0 + z1) / 2] * 2
    return [a + (b - a) * i / (n - 1) for i in range(n)]


def slide_length(room):
    """The longest slide that fits `room` mm of depth."""
    fits = [s for s in SLIDE_LENGTHS if s <= room]
    return fits[-1] if fits else None


def hole(at, inward, d, depth, out=1.0):
    """A cylinder cut starting `out` mm outside a face at `at`, going `depth` mm along `inward`."""
    a = tuple(at[i] - inward[i] * out for i in range(3))
    b = tuple(at[i] + inward[i] * depth for i in range(3))
    return Cut("cyl", a, b, d)


def circle(cu, cv, r, n=16):
    return [(cu + r * math.cos(2 * math.pi * i / n), cv + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def cylinder(name, axis, cu, cv, r, s0, s1, finish="metal", group=None, n=16, origin=(0, 0, 0), rz=0.0):
    """A display cylinder along `axis`, centred on (cu, cv) in the other two axes."""
    return Part(name, "hardware", poly=circle(cu, cv, r, n), axis=axis, span=(min(s0, s1), max(s0, s1)),
                board=False, finish=finish, group=group, origin=origin, rz=rz, material="")


def solid(name, x0, x1, y0, y1, z0, z1, finish="metal", group=None, origin=(0, 0, 0), rz=0.0):
    return Part(name, "hardware", (min(x0, x1), min(y0, y1), min(z0, z1)), (max(x0, x1), max(y0, y1), max(z0, z1)),
                board=False, finish=finish, group=group, origin=origin, rz=rz, material="")


# --- handles, in a front's frame: u along its width (x), the face at y = 0, its back at y = t, z up

def handle(kind, name, u, v, t, horizontal, spacing, finish, group, origin=(0, 0, 0), rz=0.0, models=True):
    """Holes (in the front's frame) and display parts of a knob or a bar pull centred on (u, v)."""
    cuts, parts = [], []
    if kind == "knob":
        cuts.append(hole((u, 0, v), (0, 1, 0), 5, t + 2))
        if models:
            parts.append(cylinder(f"{name} knob stem", "y", u, v, 6, -18, 0, finish, group, origin=origin, rz=rz))
            parts.append(cylinder(f"{name} knob", "y", u, v, 15, -32, -18, finish, group, origin=origin, rz=rz))
    elif kind == "pull":
        h = spacing / 2
        ends = [(u - h, v), (u + h, v)] if horizontal else [(u, v - h), (u, v + h)]
        for a, b in ends:
            cuts.append(hole((a, 0, b), (0, 1, 0), 5, t + 2))
            if models:
                parts.append(cylinder(f"{name} pull post", "y", a, b, 5, -30, 0, finish, group, origin=origin, rz=rz))
        if models:
            ext = 0.2 * spacing + 20
            if horizontal:
                parts.append(_bar("x", u - h - ext, u + h + ext, v, f"{name} pull", finish, group, origin, rz))
            else:
                parts.append(_bar("z", v - h - ext, v + h + ext, u, f"{name} pull", finish, group, origin, rz))
    return cuts, parts


def _bar(axis, s0, s1, at, name, finish, group, origin, rz):
    """A round bar 30 mm off the face (y = -30), along x (at = z) or z (at = x)."""
    r = 6
    if axis == "x":   # poly plane is (y, z)
        poly = circle(-30, at, r, 12)
    else:             # axis z: poly plane is (x, y)
        poly = [(x, y) for (x, y) in circle(at, -30, r, 12)]
    return Part(name, "hardware", poly=poly, axis=axis, span=(s0, s1), board=False, finish=finish, group=group,
                origin=origin, rz=rz, material="")


def finger_groove(u0, u1, v_edge, down, t):
    """A rounded (here square) groove 20 high, 10 deep, its middle 25 mm in from the grip edge."""
    vm = v_edge - 25 if down else v_edge + 25
    return Cut("box", (u0 - 1, -1, vm - 10), (u1 + 1, min(10, t - 4), vm + 10))


# --- hinges, in a door's frame

def hinge_parts(name, u_edge, inward, zs, t, group, origin=(0, 0, 0), rz=0.0, models=True):
    """Cup holes in the door's back and the hinge models. `inward` is +1 when the door's body is
    at u > u_edge (hinged on its left edge)."""
    cuts, parts = [], []
    uc = u_edge + inward * CUP_INSET
    for i, z in enumerate(zs):
        cuts.append(hole((uc, t, z), (0, -1, 0), CUP_D, CUP_DEPTH))
        if models:
            parts.append(cylinder(f"{name} hinge {i + 1} cup", "y", uc, z, CUP_D / 2 - 0.5, t - CUP_DEPTH + 1, t + 2,
                                  "metal", group, origin=origin, rz=rz))
            a, b = sorted((uc, u_edge - inward * 4))
            parts.append(solid(f"{name} hinge {i + 1} arm", a, b, t + 2, t + 40, z - 9, z + 9, "metal", group,
                               origin=origin, rz=rz))
    return cuts, parts


def plate_holes(x_face, inward_x, y_front, zs):
    """Hinge plate screw holes in a side: two per hinge, 37 mm behind the opening, 32 apart."""
    cuts = []
    for z in zs:
        for dz in (-PITCH / 2, PITCH / 2):
            cuts.append(hole((x_face, y_front + SETBACK, z + dz), (inward_x, 0, 0), SCREW_D, SCREW_DEPTH))
    return cuts


def pin_rows(x_face, inward_x, y_front, y_back, z_from, z_to, shelf_zs):
    """32 mm rows of 5 mm shelf-pin holes: three holes round each shelf, front and back rows."""
    cuts = []
    zs = set()
    for z in shelf_zs:
        k0 = round((z - z_from) / PITCH)
        for k in (k0 - 1, k0, k0 + 1):
            zk = z_from + k * PITCH
            if z_from + 20 <= zk <= z_to - 20:
                zs.add(round(zk, 3))
    for z in sorted(zs):
        for y in (y_front + SETBACK, y_back - SETBACK):
            cuts.append(hole((x_face, y, z), (inward_x, 0, 0), PIN_D, PIN_DEPTH))
    return cuts


def leg(name, x, y, h, finish="black"):
    return [cylinder(f"{name}", "z", x, y, 20, 0, h - 8, finish), cylinder(f"{name} foot", "z", x, y, 26, 0, 8, "rubber"),
            cylinder(f"{name} plate", "z", x, y, 32, h - 8, h, finish)]


def caster(name, x, y, h):
    return [solid(f"{name} plate", x - 40, x + 40, y - 40, y + 40, h - 4, h, "metal"),
            solid(f"{name} fork", x - 22, x + 22, y - 25, y + 25, h - 30, h - 4, "metal"),
            Part(f"{name} wheel", "hardware", poly=circle(y, (h - 30) / 2, (h - 30) / 2, 16), axis="x",
                 span=(x - 12, x + 12), board=False, finish="rubber", material="")]
