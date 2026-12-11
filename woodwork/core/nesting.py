"""Cutting layouts: boards on sheets, guillotine cuts, with the saw kerf, the edge trim and the
grain. Grained parts are laid with their length running the way the sheet's grain runs.
"""
from dataclasses import dataclass, field


@dataclass
class Placed:
    name: str
    x: float          # from the sheet's trimmed corner, along its length
    y: float
    l: float          # along the sheet's length
    w: float
    rotated: bool


@dataclass
class Sheet:
    length: float
    width: float
    parts: list = field(default_factory=list)

    def used(self):
        return sum(p.l * p.w for p in self.parts)


def nest(parts, sheet, kerf=3.0, trim=10.0, grain=True):
    """parts: [(name, length, width, grain_bound)]. Returns (sheets, oversize)."""
    SL, SW = sheet[0] - 2 * trim, sheet[1] - 2 * trim
    todo = sorted(parts, key=lambda p: (-max(p[1], p[2]), -min(p[1], p[2])))
    sheets, free_by_sheet, oversize = [], [], []
    for name, L, W, bound in todo:
        options = [(L, W, False)]
        if not (grain and bound) and abs(L - W) > 0.1:
            options.append((W, L, True))
        if not any(l <= SL + 0.01 and w <= SW + 0.01 for l, w, _ in options):
            oversize.append((name, L, W))
            continue
        best = None
        for si, frees in enumerate(free_by_sheet):
            for fi, (fx, fy, fl, fw) in enumerate(frees):
                for l, w, rot in options:
                    if l <= fl + 0.01 and w <= fw + 0.01:
                        score = (min(fl - l, fw - w), max(fl - l, fw - w))
                        if best is None or (si, score) < (best[0], best[1]):
                            best = (si, score, fi, l, w, rot)
            if best is not None and best[0] == si:
                break
        if best is None:
            sheets.append(Sheet(sheet[0], sheet[1]))
            free_by_sheet.append([(0.0, 0.0, SL, SW)])
            si = len(sheets) - 1
            l, w, rot = next((o for o in options if o[0] <= SL + 0.01 and o[1] <= SW + 0.01))
            best = (si, None, 0, l, w, rot)
        si, _, fi, l, w, rot = best
        fx, fy, fl, fw = free_by_sheet[si].pop(fi)
        sheets[si].parts.append(Placed(name, fx + trim, fy + trim, l, w, rot))
        # guillotine: split along the shorter leftover
        rl, rw = fl - l - kerf, fw - w - kerf
        if rl > rw:
            a = (fx + l + kerf, fy, rl, fw)            # the strip beside, full width
            b = (fx, fy + w + kerf, l, rw)              # above the part
        else:
            a = (fx + l + kerf, fy, rl, w)
            b = (fx, fy + w + kerf, fl, rw)
        for r in (a, b):
            if r[2] > 20 and r[3] > 20:
                free_by_sheet[si].append(r)
    return sheets, oversize
