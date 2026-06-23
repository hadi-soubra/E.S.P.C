"""Generation fill layer — Mechanic J: [22] AI plant description, [23] scope anchor, current date.

[22] is generated from the IGA (which holds the facility context), in the style of the sample
plant description, and is editable afterward. Needs the IGA + an Anthropic API key; absent
either it falls back to needs_user_input (AI fenced away from load-bearing fields).
[23] is the Scope-of-Works section anchor; its body is regenerated separately (espc.scope) - here
the [23] control itself is left blank.
"""

from __future__ import annotations

from espc.common import ai
from espc.common.dates import today_ddmmmyy
from espc.common.pdftext import section_text
from espc.fill.base import EMPTY, TEXT, FieldValue
from espc.matrix.registry import Registry

_FACILITY_KEYWORDS = ["plant consists", "chiller", "cooling tower", "TES", "facility", "premise"]
_22_SYSTEM = (
    "You write the plant/premise description paragraph for an energy savings performance contract, "
    "using ONLY facts present in the supplied facility text. Do NOT invent numbers. Match the EXEMPLAR's "
    "layout (a short opening sentence then one fact per line). Output only the description, no preamble."
)
_22_EXEMPLAR = (
    "The premise consists of <plant> and its associated facilities including offices. It was commissioned "
    "in <year>. It consists of <chillers>.\nTotal Installed Capacity: <TR> + <TES tank>.\nEach Chiller has "
    "its own dedicated Primary Chilled water pump.\nHeat is rejected through <cooling towers>.\n"
    "For more details, please refer to Employer's ANNEX-3 (Technical Facility Profile) of the RFP package."
)


def fill_generation(
    registry: Registry,
    *,
    iga_path: str | None = None,
    generate=None,
) -> list[FieldValue]:
    gen = generate or ai.generate  # resolved at call time so the real key / monkeypatching works
    out: list[FieldValue] = []

    f22 = registry.get(22)
    if iga_path and ai.ai_available():
        facility = section_text(iga_path, _FACILITY_KEYWORDS, max_chars=6000)
        user = f"EXEMPLAR (match this layout):\n{_22_EXEMPLAR}\n\nFACILITY TEXT (from the IGA):\n{facility}"
        out.append(FieldValue(22, f22.semantic_key, TEXT, text=gen(_22_SYSTEM, user, max_tokens=700),
                              provenance="AI plant description from the IGA"))
    else:
        out.append(FieldValue(22, f22.semantic_key, TEXT, text="", needs_user_input=True,
                              provenance="AI generation",
                              conflicts=("needs the IGA upload + ANTHROPIC_API_KEY",)))

    f23 = registry.get(23)
    out.append(FieldValue(23, f23.semantic_key, EMPTY, text="",
                          provenance="locked: Scope of Work kept as-is unless the user edits it"))

    # Current Date ([83]) - the date the contract is generated, in dd-mmm-yy.
    for f in registry:
        if f.source.kind == "current_date":
            out.append(FieldValue(f.marker, f.semantic_key, TEXT, text=today_ddmmmyy(),
                                  provenance="generated: contract date (today)"))
    return out
