"""User-input fill layer — Mechanic H (typed fields + dropdown triggers) and [4] File Name.

These have no source document: the wizard collects them. This layer declares which
fields the wizard must ask for (with their titles) and accepts the provided values.
[46]/[54] are dropdown triggers (names chosen from the Stakeholders list); [48]/[56]
are the office phones the sheet cannot supply.
"""

from __future__ import annotations

from espc.fill.base import TEXT, USER_INPUT, FieldValue
from espc.matrix.registry import Registry


def fill_userinput(
    registry: Registry,
    *,
    provided: dict[int, str] | None = None,
) -> list[FieldValue]:
    provided = provided or {}
    out: list[FieldValue] = []

    for f in registry:  # Mechanic H typed fields and dropdown triggers
        if f.mechanic.name != "H":
            continue
        if f.marker in provided and provided[f.marker]:
            out.append(FieldValue(f.marker, f.semantic_key, TEXT, text=provided[f.marker],
                                  provenance="user input"))
        else:
            out.append(FieldValue(f.marker, f.semantic_key, USER_INPUT, text="",
                                  needs_user_input=True, provenance=f"wizard prompt: {f.title}"))

    # File Name fields ([4] File Name, [80] IGA File Name) are EXACTLY what the user types -
    # no auto-derivation from the uploaded filename.
    for f in registry:
        if f.source.kind == "filename":
            val = provided.get(f.marker, "") if provided else ""
            out.append(FieldValue(f.marker, f.semantic_key, TEXT, text=val,
                                  needs_user_input=not val, provenance="user input (file name)"))
    return out
