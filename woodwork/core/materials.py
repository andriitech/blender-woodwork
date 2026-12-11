"""Board materials: colour for the model, sheet size, grain and price for the cut list.

Five come built in (Birch plywood, MDF, White melamine, Oak and Glass), plus any you
register: a painted MDF in your colour, a prefinished maple plywood... `register()` adds or
replaces one for the whole session; a design keeps its own in the Woodwork settings
(`materials`), so they are back when the file opens.
"""
from dataclasses import dataclass, asdict


@dataclass
class Material:
    name: str
    color: str = "#D9C4A0"          # sRGB hex, for the model
    roughness: float = 0.6
    grain: bool = True              # a board's length must run along the grain
    sheet: tuple = (2440, 1220)     # sheet length x width, mm (along the grain first)
    price_sheet: object = 0.0       # per sheet (any currency), or by thickness: {"18": 125, "6": 55, "default": 90}
    price_m: float = 0.0            # per metre bought to length (worktop stock)
    stock: tuple = (3000, 640)      # worktop stock: length x depth bought to length
    banding: bool = True            # its visible edges get banding tape (painted MDF: no)
    worktop: bool = False           # bought to length when it is a worktop, not laid out on sheets
    wood: str = ""                  # 'oak', 'birch', 'walnut'... for a procedural grain in Blender
    transparent: bool = False

    def as_dict(self):
        return asdict(self)


CATALOG = {}


def register(name, **kw):
    """Add a material, or change one: `register("Sage MDF", base="MDF", color="#7C8670")`."""
    base = kw.pop("base", None)
    src = CATALOG.get(base or name)
    data = src.as_dict() if src else {}
    data.update(kw)
    data["name"] = name
    if isinstance(data.get("sheet"), list):
        data["sheet"] = tuple(data["sheet"])
    if isinstance(data.get("stock"), list):
        data["stock"] = tuple(data["stock"])
    CATALOG[name] = Material(**data)
    return CATALOG[name]


def get(name):
    if name not in CATALOG:
        raise KeyError(f"unknown material '{name}': one of {', '.join(CATALOG)}, or register it first")
    return CATALOG[name]


def load(entries):
    """Materials stored with a design (Woodwork settings), as a list of dicts."""
    for e in entries or ():
        e = dict(e)
        register(e.pop("name"), **e)


register("Birch plywood", color="#E3CFA6", roughness=0.55, grain=True, price_sheet=145.0, wood="birch")
register("MDF", color="#C9B48F", roughness=0.7, grain=False, price_sheet=62.0, banding=False)
register("White melamine", color="#F1F0EC", roughness=0.35, grain=False, price_sheet=58.0)
register("Oak", color="#C49A6C", roughness=0.5, grain=True, price_sheet=260.0, price_m=120.0, worktop=True,
         stock=(3000, 640), wood="oak")
register("Glass", color="#CFE3E8", roughness=0.05, grain=False, price_sheet=0.0, banding=False, transparent=True)

# Hardware finishes, for the models only
FINISHES = {"metal": ("#BFC3C7", 0.3, 1.0), "black": ("#1D1D1F", 0.45, 0.2), "brass": ("#B8914F", 0.3, 1.0),
            "glass": ("#CFE3E8", 0.05, 0.0), "rubber": ("#2A2A2A", 0.8, 0.0)}
