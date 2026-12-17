"""Extract and enforce an episode glossary."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from ..inference import translate
from ..prompting import prompts
from ..subtitle_io import Cue

if TYPE_CHECKING:
    from openai import OpenAI


def build_glossary(
    cues: list[Cue],
    synopsis: str | None,
    target: str,
    *,
    client: OpenAI | None = None,
    model: str = translate.DEFAULT_MODEL,
    complete_fn: Callable[..., str] = translate.complete,
) -> dict[str, str]:
    """Extract `源词 -> rendering` pairs from the whole episode. One LLM call."""
    client = client or translate.make_client()
    episode = "\n".join(c.text for c in cues)
    prompt = prompts.glossary_prompt(episode, target, synopsis)
    raw = complete_fn(client, prompt, model)
    return _parse_glossary(raw)


def _parse_glossary(raw: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in raw.splitlines():
        if "->" not in line:
            continue
        src, _, tgt = line.partition("->")
        src, tgt = src.strip(), tgt.strip()
        if src and tgt:
            out[src] = tgt
    return out


def enforce(text: str, glossary: dict[str, str]) -> str:
    """Replace any source term that leaked untranslated with its agreed rendering."""
    for src, tgt in glossary.items():
        text = text.replace(src, tgt)
    return text
