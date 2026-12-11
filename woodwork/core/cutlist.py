"""Cut list: every Woodwork board with its size, banding and grain; the hardware; the banding to
buy; the sheets from cutting layouts; worktops bought to length; and a cost estimate.

Written as CSV, as an HTML report (print it to PDF from a browser) with an SVG cutting diagram
per sheet, and as a DXF per sheet for a CNC.
"""
import csv
import io
import json
import math
from collections import OrderedDict

from . import materials, schema
from .nesting import nest

DEFAULT_PRICES = {
    "Hinge": 4.5, "Bar pull": 9.0, "Knob": 5.0, "Drawer slide, full extension": 22.0, "Drawer slide, undermount": 48.0,
    "Shelf pin": 0.15, "Dowel": 0.08, "Confirmat screw": 0.12, "Wood screw": 0.06, "Pocket screw": 0.08,
    "Cam lock": 0.6, "Biscuit": 0.07, "Domino": 0.35, "Adjustable leg": 2.5, "Caster": 9.0, "Glass": 25.0,
    "Wall screw": 0.25, "Cabinet hanger": 6.0, "Steel wall rail": 9.0, "Connector bolt": 0.9, "Levelling foot": 2.0,
}


def _edges(banding):
    return banding.split() if banding else []


def _cut_size(size, banding, tape):
    """The size to saw: less the tape on each banded edge."""
    L, W, T = size
    for e in _edges(banding):
        n = int(e[1:]) if len(e) > 1 else 1
        if e[0] == "L":       # edges along the length: take from the width
            W -= tape * n
        else:
            L -= tape * n
    return (round(L, 1), round(W, 1), T)


class CutList:
    def __init__(self, models, settings=None):
        self.s = schema.check(schema.SETTINGS, settings or {}, "Woodwork settings")
        materials.load(json.loads(self.s["materials"]) if self.s["materials"] else [])
        prices = dict(DEFAULT_PRICES)
        if self.s["prices"]:
            prices.update(json.loads(self.s["prices"]))
        self.prices = prices
        tape = self.s["banding"]
        cut = self.s["cut_sizes"] == "cut" and tape > 0
        rows = OrderedDict()
        self.worktops = []
        self.boards = 0
        banding_mm = {}
        for m in models:
            for p in m.parts:
                if not p.board or not p.size:
                    continue
                M = materials.get(p.material)
                if p.role == "worktop" and M.worktop:
                    self.worktops.append(dict(part=p.name, length=p.size[0], width=p.size[1], thickness=p.size[2],
                                              material=p.material, note=p.note))
                    continue
                size = tuple(round(v, 1) for v in p.size)
                if not M.grain:   # longest side first
                    size = (max(size[0], size[1]), min(size[0], size[1]), size[2])
                band = p.banding if (tape > 0 and M.banding) else ""
                csize = _cut_size(size, band, tape) if cut else size
                key = (p.material, csize, band, M.grain and p.grain, p.note)
                rows.setdefault(key, []).append(p.name)
                self.boards += 1
                for e in _edges(band):
                    n = int(e[1:]) if len(e) > 1 else 1
                    length = size[0] if e[0] == "L" else size[1]
                    k = (p.material, size[2])
                    banding_mm[k] = banding_mm.get(k, 0) + length * n
        self.rows = [dict(qty=len(names), length=k[1][0], width=k[1][1], thickness=k[1][2], material=k[0],
                          grain=k[3], banding=k[2], note=k[4], parts=names) for k, names in rows.items()]
        self.rows.sort(key=lambda r: (r["material"], r["thickness"], -r["length"], -r["width"]))
        self.banding = [dict(material=k[0], thickness=k[1], metres=round(v / 1000 * 1.1, 2)) for k, v in banding_mm.items()]
        hw = OrderedDict()
        for m in models:
            for h in m.hardware:
                key = (h.item, h.unit)
                hw[key] = hw.get(key, 0) + h.qty
        self.hardware = [dict(item=k[0], qty=round(v, 2), unit=k[1]) for k, v in sorted(hw.items())]
        self._layouts()
        self._cost()

    def _layouts(self):
        groups = OrderedDict()
        for r in self.rows:
            for name in r["parts"]:
                groups.setdefault((r["material"], r["thickness"]), []).append((name, r["length"], r["width"], r["grain"]))
        self.sheets, self.oversize = [], []
        for (mat, t), parts in groups.items():
            M = materials.get(mat)
            sheets, over = nest(parts, M.sheet, self.s["kerf"], self.s["trim"], M.grain)
            self.oversize += [dict(part=n, length=l, width=w, material=mat, reason="larger than the sheet") for n, l, w in over]
            if not sheets:
                continue
            area = sum(sh.used() for sh in sheets)
            total = len(sheets) * M.sheet[0] * M.sheet[1]
            self.sheets.append(dict(material=mat, thickness=t, sheets=len(sheets), layouts=sheets,
                                    sheet=M.sheet, area_m2=round(area / 1e6, 2),
                                    yield_pct=round(100 * area / total, 1) if total else 0.0))

    def price_of(self, item):
        best = None
        for k, v in self.prices.items():
            if item.startswith(k) and (best is None or len(k) > len(best[0])):
                best = (k, v)
        return best[1] if best else 0.0

    def _cost(self):
        lines = []
        for sh in self.sheets:
            M = materials.get(sh["material"])
            price = M.price_sheet
            if isinstance(price, dict):        # by thickness: {"18": 125, "6": 55}
                price = price.get(f"{sh['thickness']:g}", price.get("default", 0.0))
            lines.append((f"{sh['material']} {sh['thickness']:g} mm, {M.sheet[0]} x {M.sheet[1]}", sh["sheets"], "sheets",
                          price))
        for wt in self.worktops:
            M = materials.get(wt["material"])
            lines.append((f"{wt['material']} worktop {wt['width']:g} x {wt['thickness']:g} mm", round(wt["length"] / 1000, 2),
                          "m", M.price_m))
        for b in self.banding:
            lines.append((f"Edge banding, {b['material']} {b['thickness']:g} mm", b["metres"], "m", self.s["banding_price"]))
        for h in self.hardware:
            lines.append((h["item"], h["qty"], h["unit"], self.price_of(h["item"])))
        self.cost = [dict(item=i, qty=q, unit=u, price=p, total=round(q * p, 2)) for i, q, u, p in lines]
        self.total = round(sum(c["total"] for c in self.cost), 2)

    # ------------------------------------------------------------------ outputs
    def csv(self):
        out = io.StringIO()
        w = csv.writer(out, lineterminator="\n")
        w.writerow(["Qty", "Length (mm)", "Width (mm)", "Thickness (mm)", "Material", "Grain", "Banding", "Note", "Parts"])
        for r in self.rows:
            w.writerow([r["qty"], f"{r['length']:g}", f"{r['width']:g}", f"{r['thickness']:g}", r["material"],
                        "grain" if r["grain"] else "", r["banding"], r["note"], ", ".join(r["parts"])])
        for wt in self.worktops:
            w.writerow([1, f"{wt['length']:g}", f"{wt['width']:g}", f"{wt['thickness']:g}", wt["material"], "grain", "",
                        "worktop, bought to length; " + wt["note"], wt["part"]])
        w.writerow([])
        w.writerow(["Hardware", "Qty", "Unit"])
        for h in self.hardware:
            w.writerow([h["item"], f"{h['qty']:g}", h["unit"]])
        w.writerow([])
        w.writerow(["Banding", "Metres (with 10 % waste)"])
        for b in self.banding:
            w.writerow([f"{b['material']} {b['thickness']:g} mm", b["metres"]])
        w.writerow([])
        w.writerow(["Sheets", "Count", "Area m2", "Yield %"])
        for sh in self.sheets:
            w.writerow([f"{sh['material']} {sh['thickness']:g} mm", sh["sheets"], sh["area_m2"], sh["yield_pct"]])
        w.writerow([])
        w.writerow(["Cost", "Qty", "Unit", "Price", "Total"])
        for c in self.cost:
            w.writerow([c["item"], f"{c['qty']:g}", c["unit"], c["price"], c["total"]])
        w.writerow(["Total", "", "", "", self.total])
        return out.getvalue()

    def sheet_svgs(self):
        """[(title, svg text)] one per sheet."""
        out = []
        for sh in self.sheets:
            for i, lay in enumerate(sh["layouts"]):
                title = f"{sh['material']} {sh['thickness']:g} mm, sheet {i + 1} of {sh['sheets']}"
                out.append((title, _sheet_svg(lay, title)))
        return out

    def sheet_dxfs(self):
        out = []
        for sh in self.sheets:
            for i, lay in enumerate(sh["layouts"]):
                out.append((f"{sh['material']}-{sh['thickness']:g}mm-sheet{i + 1}", _sheet_dxf(lay)))
        return out

    def html(self, title="Cut list"):
        cur = self.s["currency"]
        h = [f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>{_e(title)}</title>",
             "<style>body{font:12px/1.4 -apple-system,Helvetica,Arial,sans-serif;margin:24px;color:#222}"
             "h1{font-size:20px}h2{font-size:15px;margin-top:28px;border-bottom:1px solid #ccc}"
             "table{border-collapse:collapse;width:100%;margin:6px 0}td,th{border:1px solid #ddd;padding:3px 6px;"
             "text-align:left;vertical-align:top}th{background:#f4f4f2}td.n{text-align:right}"
             ".box{width:10px;height:10px;border:1px solid #888;display:inline-block}"
             "svg{max-width:100%;height:auto;border:1px solid #eee;margin:8px 0}"
             "@media print{h2{page-break-before:auto}.sheet{page-break-inside:avoid}}</style></head><body>",
             f"<h1>{_e(title)}</h1><p>{self.boards} boards, sizes {self.s['cut_sizes']}"
             f"{' (less ' + format(self.s['banding'], 'g') + ' mm tape per banded edge)' if self.s['cut_sizes'] == 'cut' else ''}."
             " Banding: L1/L2 edges along the length, W1/W2 along the width.</p>"]
        by = OrderedDict()
        for r in self.rows:
            by.setdefault((r["material"], r["thickness"]), []).append(r)
        for (mat, t), rows in by.items():
            h.append(f"<h2>{_e(mat)}, {t:g} mm</h2><table><tr><th></th><th>Qty</th><th>Length</th><th>Width</th>"
                     "<th>Grain</th><th>Banding</th><th>Parts</th></tr>")
            for r in rows:
                note = f"<br><i>{_e(r['note'])}</i>" if r["note"] else ""
                h.append(f"<tr><td><span class=box></span></td><td class=n>{r['qty']}</td><td class=n>{r['length']:g}</td>"
                         f"<td class=n>{r['width']:g}</td><td>{'grain' if r['grain'] else ''}</td><td>{r['banding']}</td>"
                         f"<td>{_e(', '.join(r['parts']))}{note}</td></tr>")
            h.append("</table>")
        if self.worktops:
            h.append("<h2>Worktops, bought to length</h2><table><tr><th>Part</th><th>Length</th><th>Width</th>"
                     "<th>Thickness</th><th>Material</th><th>Note</th></tr>")
            for w in self.worktops:
                h.append(f"<tr><td>{_e(w['part'])}</td><td class=n>{w['length']:g}</td><td class=n>{w['width']:g}</td>"
                         f"<td class=n>{w['thickness']:g}</td><td>{_e(w['material'])}</td><td>{_e(w['note'])}</td></tr>")
            h.append("</table>")
        h.append("<h2>Hardware</h2><table><tr><th></th><th>Item</th><th>Qty</th></tr>")
        for x in self.hardware:
            h.append(f"<tr><td><span class=box></span></td><td>{_e(x['item'])}</td><td class=n>{x['qty']:g} {x['unit']}</td></tr>")
        h.append("</table><h2>Edge banding</h2><table><tr><th>Banding</th><th>Metres (10 % waste)</th></tr>")
        for b in self.banding:
            h.append(f"<tr><td>{_e(b['material'])} {b['thickness']:g} mm</td><td class=n>{b['metres']}</td></tr>")
        h.append("</table><h2>Sheets</h2><table><tr><th>Material</th><th>Sheets</th><th>Parts m²</th><th>Yield</th></tr>")
        for sh in self.sheets:
            h.append(f"<tr><td>{_e(sh['material'])} {sh['thickness']:g} mm ({sh['sheet'][0]} x {sh['sheet'][1]})</td>"
                     f"<td class=n>{sh['sheets']}</td><td class=n>{sh['area_m2']}</td><td class=n>{sh['yield_pct']} %</td></tr>")
        h.append("</table>")
        if self.oversize:
            h.append("<p><b>Not laid out:</b> " + ", ".join(f"{_e(o['part'])} ({o['length']:g} x {o['width']:g}, {o['reason']})"
                                                         for o in self.oversize) + "</p>")
        h.append(f"<h2>Cost estimate</h2><table><tr><th>Item</th><th>Qty</th><th>Price</th><th>Total</th></tr>")
        for c in self.cost:
            h.append(f"<tr><td>{_e(c['item'])}</td><td class=n>{c['qty']:g} {c['unit']}</td><td class=n>{cur}{c['price']:,.2f}</td>"
                     f"<td class=n>{cur}{c['total']:,.2f}</td></tr>")
        h.append(f"<tr><th colspan=3>Total</th><th class=n>{cur}{self.total:,.2f}</th></tr></table>")
        h.append("<h2>Cutting diagrams</h2>")
        for t, svg in self.sheet_svgs():
            h.append(f"<div class=sheet><h3>{_e(t)}</h3>{svg}</div>")
        h.append("</body></html>")
        return "\n".join(h)


def _e(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


PALETTE = ["#E8D5B0", "#D6E4C8", "#CADCE8", "#EBD0D0", "#E4D8EE", "#F0E2C0", "#D0E8E0", "#E8E0D0"]


def _sheet_svg(lay, title):
    L, W = lay.length, lay.width
    s = 0.4
    pad = 30
    out = [f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {L * s + 2 * pad:.0f} {W * s + 2 * pad + 10:.0f}' "
           f"width='{L * s + 2 * pad:.0f}' height='{W * s + 2 * pad + 10:.0f}' font-family='Helvetica,Arial' font-size='9'>",
           f"<text x='{pad}' y='18' font-size='12'>{_e(title)}  ({L:g} x {W:g} mm, {100 * lay.used() / (L * W):.0f} % used)</text>",
           f"<rect x='{pad}' y='{pad}' width='{L * s:.1f}' height='{W * s:.1f}' fill='#fafaf7' stroke='#333'/>"]
    for i, p in enumerate(lay.parts):
        x, y, l, w = pad + p.x * s, pad + p.y * s, p.l * s, p.w * s
        out.append(f"<rect x='{x:.1f}' y='{y:.1f}' width='{l:.1f}' height='{w:.1f}' fill='{PALETTE[i % len(PALETTE)]}' "
                   f"stroke='#555' stroke-width='0.6'/>")
        if l > 40 and w > 12:
            fs = max(5, min(9, w / 2.2, l / max(6, len(p.name)) * 1.6))
            out.append(f"<text x='{x + 3:.1f}' y='{y + fs + 1:.1f}' font-size='{fs:.1f}'>{_e(p.name)}</text>")
            out.append(f"<text x='{x + 3:.1f}' y='{y + 2 * fs + 2:.1f}' font-size='{fs * 0.85:.1f}' fill='#555'>"
                       f"{p.l:g} x {p.w:g}{' (turned)' if p.rotated else ''}</text>")
    out.append("</svg>")
    return "".join(out)


def _sheet_dxf(lay):
    """An R12 DXF: the sheet and every part as closed polylines, the part names as text."""
    o = ["0", "SECTION", "2", "ENTITIES"]

    def rect(x, y, l, w, layer):
        o.extend(["0", "POLYLINE", "8", layer, "66", "1", "70", "1"])
        for px, py in ((x, y), (x + l, y), (x + l, y + w), (x, y + w)):
            o.extend(["0", "VERTEX", "8", layer, "10", f"{px:.2f}", "20", f"{py:.2f}", "30", "0"])
        o.extend(["0", "SEQEND"])

    rect(0, 0, lay.length, lay.width, "SHEET")
    for p in lay.parts:
        rect(p.x, p.y, p.l, p.w, "PARTS")
        o.extend(["0", "TEXT", "8", "LABELS", "10", f"{p.x + 5:.2f}", "20", f"{p.y + 5:.2f}", "30", "0", "40", "12",
                  "1", p.name])
    o.extend(["0", "ENDSEC", "0", "EOF"])
    return "\n".join(o) + "\n"
