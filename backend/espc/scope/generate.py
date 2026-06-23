"""Regenerate each Scope-of-Works sub-section body for the current client.

For each detected sub-section, the AI rewrites the body from the scope source docs
(Annex 6 ESPC scope, Annex 8 SCADA scope, RFP) + any manual additions, matching the
template's existing body as a style exemplar. Deterministic values are passed in and
inlined - the model never invents figures. The AI call is injectable for testing.
"""

from __future__ import annotations

from espc.common import ai
from espc.scope.sections import find_scope_sections, slug, _text

_SYSTEM = (
    "You write ONE sub-section body of an ESPC (Energy Savings Performance Contract) Scope of Works. "
    "Match the STYLE EXEMPLAR's format exactly (same kind of short bullet/paragraph lines). "
    "Use ONLY facts from the SOURCE MATERIAL and the KNOWN VALUES; do NOT invent numbers or commitments. "
    "Inline the known values where relevant. Output only the body lines (one item per line), no heading, "
    "no preamble, no markdown."
)


def _prompt(title: str, exemplar: str, source: str, values: str, manual: str) -> tuple[str, str]:
    user = (
        f"SUB-SECTION: {title}\n\n"
        f"STYLE EXEMPLAR (match this format and length):\n{exemplar or '(short bullet list)'}\n\n"
        f"SOURCE MATERIAL (this client's scope docs):\n{source[:18000]}\n\n"
        f"KNOWN VALUES (inline where relevant):\n{values or '(none)'}\n\n"
        f"EXTRA SCOPE ITEMS TO INCLUDE:\n{manual or '(none)'}"
    )
    return _SYSTEM, user


def generate_scope(
    root,
    source_text: str,
    values: str = "",
    manual: str = "",
    *,
    generate=None,
) -> dict[str, str]:
    """Return {section_slug: regenerated body text (newline-separated lines)} for every sub-section."""
    gen = generate or ai.generate  # resolved at call time so the real key / monkeypatching works
    out: dict[str, str] = {}
    for s in find_scope_sections(root):
        exemplar = "\n".join(_text(p) for p in s.body if _text(p))
        system, user = _prompt(s.title, exemplar, source_text, values, manual)
        out[slug(s.title)] = gen(system, user, max_tokens=1200)
    return out
