"""Central Anthropic helper — the ONLY place the engine calls a model.

AI is fenced to the two generative fields ([22] plant description, [23] scope prose).
The key comes from the ANTHROPIC_API_KEY environment variable; if it is absent,
`ai_available()` is False and callers fall back to needs-input (no fabricated content).
"""

from __future__ import annotations

import os

MODEL = "claude-sonnet-4-6"  # prose generation; all numeric/legal fields stay deterministic


def _load_env_file() -> None:
    """Load backend/.env (KEY=VALUE lines) into the environment if present, without overriding
    variables already set. Lets the user drop ANTHROPIC_API_KEY in a file instead of the shell."""
    from espc.common.paths import BACKEND_DIR

    env = BACKEND_DIR / ".env"
    if not env.exists():
        return
    for line in env.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        os.environ.setdefault(key.strip(), val.strip().strip('"').strip("'"))


_load_env_file()


def ai_available() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY"))


def generate(system: str, user: str, *, max_tokens: int = 900) -> str:
    """Single-turn generation. Raises if no key is configured."""
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise RuntimeError("ANTHROPIC_API_KEY is not set")
    import anthropic

    client = anthropic.Anthropic(api_key=key)
    msg = client.messages.create(
        model=MODEL,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    return "".join(block.text for block in msg.content if block.type == "text").strip()
