"""Sample distinct translations at increasing temperatures."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from ..inference import translate
from ..prompting import prompts

if TYPE_CHECKING:
    from openai import OpenAI

DEFAULT_TEMPS = (0.6, 0.7, 0.8, 0.9, 1.0, 1.1)


def generate_candidates(
    text: str,
    target: str,
    *,
    context: str | None = None,
    glossary: dict[str, str] | None = None,
    examples: list[tuple[str, str]] | None = None,
    register: str | None = None,
    n: int = 6,
    temps: tuple[float, ...] = DEFAULT_TEMPS,
    client: OpenAI | None = None,
    model: str = translate.DEFAULT_MODEL,
    complete_fn: Callable[..., str] = translate.complete,
) -> list[str]:
    """Return up to `n` distinct candidate translations, order preserved."""
    client = client or translate.make_client()
    prompt = prompts.advanced_prompt(
        text, target, context=context, glossary=glossary, examples=examples, register=register
    )
    cands = [complete_fn(client, prompt, model, t) for t in temps[:n]]
    return list(dict.fromkeys(c for c in cands if c))  # order-preserving dedup, drop empties
