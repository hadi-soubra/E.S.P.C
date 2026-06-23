"""Stakeholders fill layer — Mechanic G (name-triggered row lookup).

The user picks a person's name from a dropdown ([46] Employer's Project Director,
[54] ESP's Representative); the dependent fields (title, mobile, email) are read
from that person's row. The sheet has a single Phone column, mapped to Mobile;
Office Phone is user input (Mechanic H, handled elsewhere).

Image fields ([76] Comm Plan, [77]-[79] stakeholder groups) are recognized here but
their rendering (image vs rebuilt table) is an open decision and needs a sheet
renderer that is not available locally; they are surfaced as pending.
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass
from pathlib import Path

import openpyxl

from espc.fill.base import IMAGE, TEXT, FieldValue
from espc.matrix.registry import Mechanic, Registry

_HEADER_ROW = 8
_COLS = {"id": 2, "org": 3, "name": 4, "role": 5, "abrv": 6, "phone": 7, "email": 8}


@dataclass(frozen=True)
class Person:
    row: int
    org: str
    name: str
    role: str
    phone: str
    email: str


def _clean(value) -> str:
    return " ".join(str(value).split()) if value is not None else ""


def load_people(path: str | Path) -> list[Person]:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        wb = openpyxl.load_workbook(path, data_only=True)
    ws = wb["Stakeholders"]
    people: list[Person] = []
    for r in range(_HEADER_ROW + 1, ws.max_row + 1):
        name = _clean(ws.cell(row=r, column=_COLS["name"]).value)
        org = _clean(ws.cell(row=r, column=_COLS["org"]).value)
        if not name or not org:
            continue
        people.append(
            Person(
                row=r,
                org=org,
                name=name,
                role=_clean(ws.cell(row=r, column=_COLS["role"]).value),
                phone=_clean(ws.cell(row=r, column=_COLS["phone"]).value),
                email=_clean(ws.cell(row=r, column=_COLS["email"]).value),
            )
        )
    return people


def classify_groups(people: list[Person], employer_name: str = "", esp_name: str = "") -> dict[str, list[Person]]:
    """Partition people into client / esp / consultant by matching the Organization
    token against the employer and ESP names; everyone else is consultant."""
    emp, esp = employer_name.lower(), esp_name.lower()
    groups: dict[str, list[Person]] = {"client": [], "esp": [], "consultant": []}
    for p in people:
        token = p.org.lower()
        if emp and token in emp:
            groups["client"].append(p)
        elif esp and token in esp:
            groups["esp"].append(p)
        else:
            groups["consultant"].append(p)
    return groups


def fill_stakeholders(
    path: str | Path,
    registry: Registry,
    *,
    employer_director: str | None = None,
    esp_representative: str | None = None,
) -> list[FieldValue]:
    people = load_people(path)
    by_name = {p.name: p for p in people}
    selection = {46: employer_director, 54: esp_representative}

    out: list[FieldValue] = []
    for f in registry.of_mechanic(Mechanic.G):
        trigger = f.source.trigger_marker
        attribute = f.source.attribute  # title | mobile_phone | email
        name = (selection.get(trigger) or "").strip()
        if not name:
            out.append(FieldValue(f.marker, f.semantic_key, TEXT, text="", needs_user_input=True,
                                  provenance=f"Stakeholders row of [{trigger}] selection",
                                  conflicts=(f"awaiting name selection for [{trigger}]",)))
            continue
        person = by_name.get(name)
        if person is None:
            out.append(FieldValue(f.marker, f.semantic_key, TEXT, text="",
                                  provenance="Stakeholders sheet",
                                  conflicts=(f"name {name!r} not found in Stakeholders sheet",)))
            continue
        value = {"title": person.role, "mobile_phone": person.phone, "email": person.email}.get(attribute, "")
        out.append(FieldValue(f.marker, f.semantic_key, TEXT, text=value,
                              provenance=f"Stakeholders row {person.row} ({attribute})"))

    # Image fields ([76]-[79]) recognized but rendering deferred.
    for f in registry.of_mechanic(Mechanic.I):
        if f.source.image_kind in ("stakeholders", "comm"):
            out.append(FieldValue(f.marker, f.semantic_key, IMAGE, image_path=None,
                                  provenance=f"{f.source.image_kind} sheet",
                                  conflicts=("image rendering pending (no local sheet renderer); decide image vs rebuilt table",)))
    return out
