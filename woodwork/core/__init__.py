"""Woodwork's geometry, without Blender: cabinets, worktops, bases, cut lists and drawings.

Everything here is plain Python and works in millimetres, so it runs (and is tested) outside
Blender too. The `woodwork.bl` package turns its models into Blender objects.
"""
from .model import Model, Part, Cut, Hardware, Mover, WoodworkError  # noqa: F401
from . import schema, materials  # noqa: F401
from .cabinet import build as build_cabinet  # noqa: F401
