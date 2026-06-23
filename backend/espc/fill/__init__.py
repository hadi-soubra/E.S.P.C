"""Fill engine: source-readers that emit FieldValues keyed by marker."""

from espc.fill.annex import fill_annex
from espc.fill.base import FieldValue
from espc.fill.generation import fill_generation
from espc.fill.iga import fill_iga
from espc.fill.loa import fill_loa
from espc.fill.schedule import fill_schedule
from espc.fill.stakeholders import classify_groups, fill_stakeholders, load_people
from espc.fill.userinput import fill_userinput

__all__ = [
    "FieldValue",
    "fill_annex",
    "fill_loa",
    "fill_stakeholders",
    "fill_userinput",
    "fill_schedule",
    "fill_iga",
    "fill_generation",
    "classify_groups",
    "load_people",
]
