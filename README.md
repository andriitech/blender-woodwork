# Woodwork for Blender

Design cabinets and kitchens in Blender, then get everything needed to build them: a cut list
with cutting diagrams, A3 shop drawings, drilling sheets with every hole placed, and a cost
estimate.

Woodwork is a Blender 4.2+ extension. The cabinet maths is plain Python, so it also runs outside
Blender.

[![Demo: an L kitchen built with Woodwork, doors and drawers opening, the sidebar, shop drawings, drilling sheets and a cutting diagram. Click to watch with sound](docs/images/preview.webp)](https://andriitech.github.io/blender-woodwork/)

▶ **[Watch the demo with sound](https://andriitech.github.io/blender-woodwork/)** (26 seconds)

## Features

- **Cabinets**: boxes, L-shaped and diagonal corner cabinets, and appliance gaps (dishwasher,
  range, fridge, oven). Each has its own doors, drawers (alone or under doors), dividers and
  shelves (on pins or fixed). Wall cabinets hang on French cleats or rails.
- **Fronts**: overlay or inset; flat, Shaker, glass or grooved; bar pulls, knobs or finger
  grooves. Hinge cups and drawer slides are modelled and drilled. Doors swing and drawers slide
  on real pivots, so you can open them in the viewport.
- **Joinery**: dowels, confirmat or plain screws, pocket screws, cam locks, biscuits, Dominos or
  dados, with every hole drilled into the boards.
- **Panels**: end panels, fillers with their return, and back covers for peninsulas.
- **Runs**: place a cabinet left or right of another. Matched cabinets share their height,
  depth and plinth. Change a width and the cabinets after it move along, round corners too.
- **Worktops**: over a run or an L, with butt joints in the corners. You can set the overhang
  per cabinet (for a breakfast bar) and add a sink cut-out. Pieces are split to the stock
  length and width.
- **Bases**: a plinth frame (riser, feet or casters) with a kick board under a whole run.
- **Cut list**: boards grouped by size, edge banding, guillotine nesting with kerf, trim and
  grain, hardware, and a cost estimate. Writes CSV, a printable HTML page with the cutting
  diagrams, and one DXF per sheet for a CNC or panel saw.
- **Shop drawings**: one A3 sheet per cabinet with front, side and iso views, overall sizes and
  its board list.
- **Drilling sheets**: every drilled board face-on, seen from the side you drill. Each hole and
  groove is measured from the board's corner, and a hole table gives diameter, depth and face or
  edge. Mirror pairs (left and right sides) share one drawing.

<table>
<tr>
<td width="50%"><img src="docs/images/cabinet.jpg" alt="A drawer cabinet up close: birch plywood carcass, drawer box on side slides, Shaker fronts"></td>
<td width="50%"><img src="docs/images/sidebar.png" alt="Blender's sidebar with the Woodwork tab: the picked cabinet's fields, edited live"></td>
</tr>
<tr>
<td>A drawer cabinet: plywood carcass, drawer boxes on full-extension slides, Shaker fronts.</td>
<td>The <b>Woodwork</b> tab in the sidebar. Pick any part of a cabinet and edit its fields live.</td>
</tr>
</table>

## Install

1. Get `woodwork-<version>.zip` from the [releases](../../releases), or build it yourself
   from a clone:

   ```bash
   blender --command extension build --source-dir woodwork --output-dir dist
   ```

2. In Blender go to **Edit > Preferences > Get Extensions**. Open the drop-down menu at the top
   right, choose **Install from Disk…** and pick the zip.
3. In the 3D view, press **N** to open the sidebar and click the **Woodwork** tab.

Blender 4.2 or later is required. The add-on asks for permission to write files, because it
saves cut lists and drawings to the folder you choose.

## Using it in Blender

Everything is in the 3D view's sidebar, under the **Woodwork** tab. **Add > Woodwork cabinet**
also adds a cabinet. Sizes are in millimetres.

### 1. Set up the design

Open **Woodwork settings**. These apply to every cabinet in the file:

| Group | What you set |
|---|---|
| General | carcass material, board and back thickness, how the back is fitted |
| Fronts | overlay or inset, style (flat, Shaker, glass, grooved), front material |
| Doors | handle type, position and finish, hinge opening angle |
| Drawers | slide type, drawer box material and thicknesses |
| Plinth | height, type (board, notched, legs, casters), setback |
| Joinery | joint for the carcass and for the inside parts, fastener spacing |
| Cut list | edge banding, saw kerf, sheet trim, currency, prices |
| Display | hardware models, drilled holes, fastener models |

### 2. Add cabinets

Under **New cabinet**, set the shape, sizes, doors, drawers and shelves, then press **Add
cabinet**. To build a run:

1. Pick a cabinet.
2. Set **Place** to *Right of picked* or *Left of picked*.
3. Keep **Match picked** on, so the new cabinet copies the height, depth and plinth of the one you picked.
4. Press **Add cabinet** again.

A corner cabinet turns the run. The next cabinet you add to its right starts along the other
wall.

### 3. Edit

Click any board of a cabinet. **Picked cabinet** shows its fields. With **Edit live** on, every
change remakes the cabinet at once, and the rest of its run follows. If a combination can't be
made (say, drawers taller than the cabinet), the message at the top of the panel says why, and
the cabinet stays as it was.

The other panels act on the picked cabinet or cabinets:

- **Drawers**: set one drawer front's height, or add a drawer above or below it.
- **Panel**: add an end panel, a filler or a back cover.
- **Material and run**: give the cabinet, its fronts or the picked boards a material; match
  other cabinets to this one.
- **Doors and drawers**: open them partway or fully, to check clearances.

### 4. Worktop and base

Pick a board in each cabinet under the worktop, then press **Worktop**. In the **Worktop**
panel you set:

- the material and thickness
- the overhangs (front, back, left, right)
- the sink cut-out: which cabinet it sits over, its size, its distance from the front edge and
  its corner radius

**Base** builds a separate plinth frame under the picked run.

### 5. Cut list and drawings

Under **Cut list and drawings**, choose a folder, then press **Cut list** and **Drawings**:

- `cutlist.csv` and `cutlist.html`: every board with its edge banding, the cutting diagrams,
  hardware and the cost
- `dxf/`: one DXF per sheet
- `drawings/<cabinet>.svg`: the A3 shop drawing
- `drawings/<cabinet> drilling.svg`: the drilling sheets (numbered when a cabinet needs several)

<table>
<tr>
<td width="50%"><img src="docs/images/drawing.png" alt="An A3 shop drawing: front and side views with sizes, iso view, board list and title block"></td>
<td width="50%"><img src="docs/images/drilling.png" alt="A drilling sheet: boards drawn face-on with hole positions and a hole table"></td>
</tr>
<tr>
<td>Shop drawing: views, overall sizes, the cabinet's boards.</td>
<td>Drilling sheet: each hole placed from the board's corner, with its diameter and depth.</td>
</tr>
</table>

![A cutting diagram: door stiles, rails and an end panel nested on a 2440 x 1220 sheet](docs/images/cutting.png)

## Using it from a script

Everything the panels do is also a Python function, which suits a whole kitchen kept as a
script:

```python
from woodwork.bl import api as ww

ww.register_material("Painted MDF", base="MDF", color="#3F5A6B", price_sheet=68.0)
ww.settings(front_style="shaker", front_material="Painted MDF", joints="confirmat")

sink = ww.cabinet(name="Sink", width=800, doors=2, shelves=0)
drawers = ww.cabinet(name="Drawers", width=600, drawers=3, doors=0, place="right", of=sink, match=True)
corner = ww.cabinet(name="Corner", shape="L-shaped", width=900, return_=900, corner="right",
                    place="right", of=drawers, match=True)
ww.cabinet(name="Pantry", width=600, doors=1, shelves=2, place="right", of=corner, match=True)

ww.edit(sink, width=900)                 # Drawers, Corner and Pantry move along
ww.worktop([sink, drawers, corner], material="Oak", cutout_over="Sink",
           cutout_length=560, cutout_width=420, cutout_radius=15)
ww.open_fronts(drawers, 0.5)

ww.cutlist("/path/to/out")
ww.drawings("/path/to/out/drawings")
```

Run a script headless with:

```bash
blender -b --factory-startup -P examples/kitchen.py -- out/kitchen
```

[`examples/kitchen.py`](examples/kitchen.py) is the kitchen in the pictures.
[`docs/usage.md`](docs/usage.md) lists every function and every field with its default and
allowed values.

The geometry also runs without Blender:

```python
from woodwork.core import build_cabinet
from woodwork.core.cutlist import CutList

m = build_cabinet({"name": "Base", "width": 600, "drawers": 3, "doors": 0})
print(CutList([m]).csv())
```

## How it is organised

| Path | What it holds |
|---|---|
| `woodwork/core/` | Plain Python: the field schema, cabinets, corners, fronts, joinery, panels, worktops, bases, nesting, cut list and drawings. All in millimetres. |
| `woodwork/bl/` | Blender: building the objects (booleans for the holes, pivots for doors and drawers), the script API, properties, operators and panels. |
| `examples/` | A kitchen made from a script. |
| `tests/` | Core tests and a headless Blender test. |
| `tools/` | Regenerates `docs/usage.md`, the README images and the demo video. |

Each cabinet is an Empty that stores its fields. Its boards are child objects, so it can always
be rebuilt from those fields. Moving or rotating the Empty moves the whole cabinet.

## Tests

```bash
python3 -m unittest discover -s tests
blender -b --factory-startup --python-exit-code 1 -P tests/blender_run.py
```

## License

MIT, see [LICENSE](LICENSE).

Check every size against your own hardware (hinges, slides, appliances) before cutting. The
drawings are generated, and the cost estimate uses the prices you enter.
