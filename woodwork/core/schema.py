"""Every field of every function, once: the Blender panels, the script API and the defaults all
read them from here. Lengths are millimetres.

A field is (key, kind, default, label, description, extra). kind is 'int', 'float', 'bool',
'enum' or 'str'; for 'enum' extra['items'] is a list of (id, label, description).
"""
from .model import WoodworkError


def F(key, kind, default, label, desc="", **extra):
    return {"key": key, "kind": kind, "default": default, "label": label, "desc": desc, **extra}


def E(*items):
    return [(i[0], i[1], i[2] if len(i) > 2 else i[1]) for i in items]


JOINTS = E(("dowels", "Dowels", "8 mm dowels, glued"),
           ("confirmat", "Confirmat screws", "7 x 50 mm one-piece cabinet screws"),
           ("screws", "Screws", "4 x 50 mm wood screws through the side"),
           ("pocket", "Pocket screws", "Pocket holes on the hidden face"),
           ("cam", "Cam locks", "15 mm cam and bolt, knock-down"),
           ("biscuit", "Biscuits", "#20 biscuits"),
           ("domino", "Dominos", "5 x 30 mm loose tenons"),
           ("dado", "Dado", "The board sits in a groove a third of the side deep"))

HANDLES = E(("pull", "Pull", "A bar pull, two holes"), ("knob", "Knob", "One hole"),
            ("groove", "Finger groove", "A groove routed along the grip edge"), ("none", "None", "Push to open"))

SETTINGS = [
    # General
    F("material", "str", "Birch plywood", "Board material", "Carcass material of new cabinets", group="General"),
    F("thickness", "float", 18.0, "Panel thickness", "Carcass boards", group="General", min=6, max=40),
    F("back", "enum", "groove", "Back", "How the back is held", group="General",
      items=E(("groove", "In a groove", "12 mm from the rear, in grooves through the sides"),
              ("rabbet", "In a rabbet", "Flush with the rear, in a step along the rear edges"),
              ("overlay", "Overlaid", "Screwed over the rear edges"),
              ("rails", "Back rails", "Two rails across the back instead of a board"),
              ("none", "None", "Open back"))),
    F("back_thickness", "float", 6.0, "Back thickness", group="General", min=3, max=25),
    # Fronts
    F("fronts", "enum", "overlay", "Fronts", group="Fronts",
      items=E(("overlay", "Overlay", "The fronts cover the carcass edges"),
              ("inset", "Inset", "The fronts sit inside the opening, flush with the carcass"))),
    F("front_style", "enum", "flat", "Front style", group="Fronts",
      items=E(("flat", "Flat"), ("shaker", "Shaker", "A frame of stiles and rails round a thin panel"),
              ("glass", "Glass", "A Shaker frame round a glass pane"),
              ("vgrooves", "Vertical grooves"), ("hgrooves", "Horizontal grooves"))),
    F("front_thickness", "float", 0.0, "Front thickness", "0: the panel thickness", group="Fronts", min=0, max=40),
    F("front_material", "str", "", "Front material", "Empty: the carcass material", group="Fronts"),
    F("frame_width", "float", 60.0, "Frame width", "Shaker stiles and rails", group="Fronts", min=35, max=150),
    F("shaker_panel", "float", 6.0, "Shaker panel thickness", group="Fronts", min=3, max=19),
    F("groove_spacing", "float", 50.0, "Groove spacing", group="Fronts", min=15, max=300),
    F("groove_depth", "float", 3.0, "Groove depth", group="Fronts", min=1, max=8),
    # Doors
    F("door_handles", "enum", "pull", "Door handles", group="Doors", items=HANDLES),
    F("handle_position", "enum", "auto", "Handle position", group="Doors",
      items=E(("auto", "Auto", "Near the top on a floor unit, near the bottom on a wall unit"),
              ("top", "Top"), ("middle", "Middle"), ("bottom", "Bottom"))),
    F("pull_spacing", "float", 128.0, "Pull hole spacing", group="Doors", min=32, max=640),
    F("handle_finish", "enum", "black", "Handle finish", group="Doors",
      items=E(("black", "Matte black"), ("brass", "Brushed brass"), ("metal", "Stainless"))),
    F("hinge_opening", "float", 110.0, "Hinge opening", "Degrees", group="Doors", min=90, max=170),
    # Drawers
    F("drawer_handles", "enum", "pull", "Drawer handles", group="Drawers", items=HANDLES),
    F("slide", "enum", "side", "Slides", group="Drawers",
      items=E(("side", "Side-mount", "12.7 mm ball-bearing slides, full extension"),
              ("undermount", "Undermount", "Hidden under the box; the box is 42 mm narrower"))),
    F("drawer_front", "enum", "separate", "Drawer fronts", group="Drawers",
      items=E(("separate", "Separate", "A front screwed onto the box"),
              ("integrated", "Integrated", "The front is the box's own front"))),
    F("drawer_box_thickness", "float", 12.0, "Drawer box thickness", group="Drawers", min=10, max=25),
    F("drawer_bottom_thickness", "float", 6.0, "Drawer bottom thickness", group="Drawers", min=3, max=19),
    F("drawer_material", "str", "", "Drawer box material", "Empty: the carcass material", group="Drawers"),
    # Plinth and wall mount
    F("plinth_height", "float", 100.0, "Plinth height", group="Plinth", min=0, max=300),
    F("plinth_type", "enum", "board", "Plinth type", group="Plinth",
      items=E(("board", "Board", "A board set back from the front"),
              ("notched", "Notched sides", "The sides are notched for a toe kick you fit along the run"),
              ("legs", "Legs", "Adjustable legs"), ("casters", "Casters", "Locking casters"))),
    F("plinth_setback", "float", 50.0, "Plinth set-back", group="Plinth", min=0, max=200),
    F("cleat_height", "float", 80.0, "Cleat height", group="Plinth", min=40, max=200),
    F("cleat_thickness", "float", 18.0, "Cleat thickness", group="Plinth", min=9, max=40),
    # Joinery
    F("joints", "enum", "dowels", "Joinery", "How the carcass boards are joined", group="Joinery", items=JOINTS),
    F("joints_inside", "enum", "dowels", "Joinery inside", "Fixed shelves and dividers", group="Joinery", items=JOINTS),
    F("fastener_spacing", "float", 150.0, "Fastener spacing", "About this far apart along a joint", group="Joinery",
      min=50, max=500),
    # Cut list
    F("banding", "float", 1.0, "Edge banding", "Tape thickness, 0 for none", group="Cut list", min=0, max=3),
    F("cut_sizes", "enum", "finished", "Sizes", group="Cut list",
      items=E(("finished", "Finished", "As in the model"), ("cut", "Cut", "Less the tape on each banded edge"))),
    F("kerf", "float", 3.0, "Saw kerf", group="Cut list", min=0, max=10),
    F("trim", "float", 10.0, "Sheet edge trim", group="Cut list", min=0, max=50),
    F("currency", "str", "$", "Currency", group="Cut list"),
    F("banding_price", "float", 1.2, "Banding price per metre", group="Cut list", min=0, max=100),
    F("prices", "str", "", "Hardware prices", "JSON: {\"Hinge, 110 degrees\": 4.5, ...}", group="Cut list"),
    F("materials", "str", "", "Design materials", "JSON list of materials registered with the design", group="Cut list"),
    # Display
    F("hardware_models", "bool", True, "Hardware models", "Show hinges, slides, handles, legs", group="Display"),
    F("drill_holes", "bool", True, "Drill holes", "Cut hinge cups, pin rows and fastener holes into the boards", group="Display"),
    F("fastener_models", "bool", False, "Fastener models", "Show dowels and screws", group="Display"),
]

CABINET = [
    F("name", "str", "Cabinet", "Name", "The prefix of every board's name"),
    F("shape", "enum", "box", "Shape",
      items=E(("box", "Box"), ("L-shaped", "Corner, L-shaped", "Two fronts at a right angle, bi-fold doors"),
              ("diagonal", "Corner, diagonal", "One door across the corner"),
              ("gap", "Appliance space", "No boards: holds a place in a run for a dishwasher, range or fridge"))),
    F("width", "float", 600.0, "Width", min=50, max=3000),
    F("height", "float", 870.0, "Height", "Including the plinth", min=100, max=3000),
    F("depth", "float", 560.0, "Depth", "Carcass, back included", min=100, max=1200),
    F("thickness", "float", 0.0, "Panel thickness", "0: the Woodwork setting", min=0, max=40),
    F("plinth", "enum", "yes", "Plinth / toe kick",
      items=E(("yes", "Yes"), ("no", "No", "None: a wall cabinet or one on a base"),
              ("base", "On a base", "Stands on a Woodwork base; keeps its overall height"))),
    F("top", "enum", "auto", "Top",
      items=E(("auto", "Auto", "Rails under a worktop on a floor unit, a full top otherwise"),
              ("full", "Full top"), ("rails", "Top rails", "A front and a back rail for a worktop"))),
    F("dividers", "int", 0, "Dividers", min=0, max=8),
    F("shelves", "int", 1, "Shelves", "In each compartment", min=0, max=12),
    F("shelf_pins", "bool", True, "Shelf pin holes", "Adjustable shelves on 5 mm pins; off: fixed and joined"),
    F("doors", "int", 1, "Doors", "0, 1, 2 or one per compartment", min=0, max=9),
    F("first_hinge", "enum", "left", "First door hinged", items=E(("left", "Left"), ("right", "Right"))),
    F("drawers", "int", 0, "Drawers", min=0, max=12),
    F("drawer_height", "float", 0.0, "Drawer front height", "0: auto (150 beside doors, all alike alone)", min=0, max=1000),
    F("drawer_heights", "str", "", "Drawer heights", "Each front from the top, comma separated, 0 shares the rest"),
    F("drawers_at", "enum", "top", "Drawers at", items=E(("top", "Top"), ("bottom", "Bottom"))),
    F("wall_mount", "enum", "none", "Wall mount",
      items=E(("none", "None"), ("cleat", "French cleat"), ("rail", "Hanging rail", "A rail for steel hangers"))),
    F("material", "str", "", "Material", "Empty: the Woodwork setting"),
    F("front_material", "str", "", "Front material", "Empty: the Woodwork setting, then the carcass material"),
    F("reveal", "float", 2.0, "Reveal", "The gap round and between the fronts", min=0.5, max=6),
    F("door_handles", "enum", "settings", "Door handles", items=E(("settings", "From settings"), *HANDLES)),
    F("drawer_handles", "enum", "settings", "Drawer handles", items=E(("settings", "From settings"), *HANDLES)),
    F("front_style", "enum", "settings", "Front style",
      items=E(("settings", "From settings"), ("flat", "Flat"), ("shaker", "Shaker"), ("glass", "Glass"),
              ("vgrooves", "Vertical grooves"), ("hgrooves", "Horizontal grooves"))),
    # corner cabinets
    F("return_", "float", 900.0, "Return", "Corner cabinets: the length of the return leg", min=300, max=2000),
    F("corner", "enum", "right", "Corner", "The side the return is on",
      items=E(("right", "Right"), ("left", "Left"))),
    F("split", "bool", True, "Split boards", "L-shaped: bottom, top and shelves in two pieces each, to nest on sheets"),
    F("corner_doors", "enum", "hinged left", "Corner doors",
      items=E(("hinged left", "Hinged left"), ("hinged right", "Hinged right"), ("none", "None"))),
    # appliance spaces
    F("appliance", "enum", "other", "Appliance",
      items=E(("dishwasher", "Dishwasher"), ("range", "Range"), ("fridge", "Fridge"), ("oven", "Oven"), ("other", "Other"))),
    F("covered", "bool", True, "Under the worktop", "The worktop runs over this space (a dishwasher); off: it stops (a range)"),
    F("placeholder", "bool", True, "Placeholder model", "A plain box in the space, to see it"),
]

PANEL = [
    F("kind", "enum", "end", "Kind",
      items=E(("end", "End panel", "Full height outside the side, from the floor to the top"),
              ("filler", "Filler", "A strip in the plane of the fronts with a return to the wall"),
              ("back", "Back cover", "A finished board over the back, for a peninsula or island"))),
    F("side", "enum", "R", "Side", items=E(("L", "Left"), ("R", "Right"), ("B", "Back"))),
    F("filler_width", "float", 50.0, "Filler width", min=10, max=300),
    F("thickness", "float", 0.0, "Thickness", "0: the cabinet's panel thickness", min=0, max=40),
    F("material", "str", "", "Material", "Empty: the front material for end panels and covers"),
]

WORKTOP = [
    F("name", "str", "Worktop", "Name"),
    F("layout", "enum", "runs", "Layout",
      items=E(("runs", "Kitchen runs", "Runs along the walls, joined in corners"),
              ("island", "Island or bench", "One rectangular top over all the cabinets"))),
    F("thickness", "float", 38.0, "Thickness", min=10, max=100),
    F("front_overhang", "float", 25.0, "Front overhang", "Past the front of the fronts", min=0, max=500),
    F("back_overhang", "float", 0.0, "Back overhang", min=0, max=600),
    F("left_overhang", "float", 0.0, "Left end overhang", min=0, max=600),
    F("right_overhang", "float", 0.0, "Right end overhang", min=0, max=600),
    F("material", "str", "Oak", "Material"),
    F("cutout_over", "str", "", "Cut-out over", "The cabinet a sink or hob cut-out is centred over"),
    F("cutout_length", "float", 0.0, "Cut-out length", "Along the run; 0 for none", min=0, max=2000),
    F("cutout_width", "float", 0.0, "Cut-out width", "Front to back", min=0, max=1000),
    F("cutout_from_front", "float", 0.0, "Cut-out from front", "Its middle from the front edge; 0 centres it", min=0, max=1000),
    F("cutout_radius", "float", 0.0, "Cut-out corner radius", min=0, max=100),
]

BASE = [
    F("name", "str", "Base", "Name"),
    F("kind", "enum", "riser", "Kind",
      items=E(("riser", "Riser", "Straight on the floor"), ("feet", "Feet", "On adjustable feet"),
              ("casters", "Casters", "On locking casters"))),
    F("height", "float", 100.0, "Height", min=30, max=400),
    F("setback", "float", 50.0, "Toe recess", "The front rail stands this far back", min=0, max=200),
    F("kick_board", "bool", True, "Kick board", "A board in front of the front rail, under the fronts"),
    F("material", "str", "", "Material", "Empty: the carcass material"),
]

GROUPS = ["General", "Fronts", "Doors", "Drawers", "Plinth", "Joinery", "Cut list", "Display"]


def defaults(fields):
    return {f["key"]: f["default"] for f in fields}


def field(fields, key):
    for f in fields:
        if f["key"] == key:
            return f
    raise KeyError(key)


def check(fields, values, what):
    """Values with the defaults filled in; unknown keys, bad enum values and numbers out of range are refused."""
    out = defaults(fields)
    keys = {f["key"]: f for f in fields}
    for k, v in (values or {}).items():
        if k == "return":
            k = "return_"
        if k not in keys:
            raise WoodworkError(f"{what}: unknown field '{k}' (one of {', '.join(keys)})")
        f = keys[k]
        if f["kind"] == "enum" and v not in [i[0] for i in f["items"]]:
            raise WoodworkError(f"{what}: {f['label']} must be one of {', '.join(i[0] for i in f['items'])}, not '{v}'")
        if f["kind"] in ("int", "float") and v is not None:
            v = int(v) if f["kind"] == "int" else float(v)
            lo, hi = f.get("min"), f.get("max")
            if (lo is not None and v < lo) or (hi is not None and v > hi):
                rng = f"{lo:g} to {hi:g}" if lo is not None and hi is not None else (f"at least {lo:g}" if lo is not None else f"at most {hi:g}")
                raise WoodworkError(f"{what}: {f['label']} must be {rng}, not {v:g}")
        out[k] = v
    return out
