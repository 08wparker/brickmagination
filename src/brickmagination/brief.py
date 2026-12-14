"""First model call: description and/or image -> short structured brief (JSON)."""

from __future__ import annotations

import json
import re

from .prompts import BRIEF_SYSTEM
from .providers import Provider, Turn


def parse_json(text: str) -> dict:
    """Parse the model's reply as a JSON object; tolerate code fences. Falls back to {"raw": text}."""
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    try:
        v = json.loads(t)
        return v if isinstance(v, dict) else {"raw": text}
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", t, re.S)
        if m:
            try:
                return json.loads(m.group(0))
            except json.JSONDecodeError:
                pass
        return {"raw": text}


def make_brief(provider: Provider, prompt: str, image: tuple[str, bytes] | None, palette_text: str,
               max_parts: int, deadline: float | None = None) -> tuple[dict, Turn]:
    """Returns (brief dict, the Turn for token accounting)."""
    text = (f"Subject / request: {prompt or '(see the reference image)'}\n\nPart cap: {max_parts} parts.\n\n"
            f"Palette (use only these colours and parts):\n{palette_text}")
    turn = provider.complete(BRIEF_SYSTEM, [{"role": "user", "text": text, "images": [image] if image else []}],
                             max_output_tokens=24576, json_output=True, deadline=deadline)
    return parse_json(turn.text), turn
