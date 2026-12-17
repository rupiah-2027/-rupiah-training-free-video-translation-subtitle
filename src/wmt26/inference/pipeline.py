"""Translate one episode in order. History belongs to one episode and target."""

from collections import deque
from dataclasses import dataclass, replace

from openai import OpenAI

from ..postprocessing.glossary import build_glossary, enforce
from ..postprocessing.postedit import postedit
from ..prompting import prompts
from ..prompting.fewshot import retrieve
from ..subtitle_io import Cue
from .candidates import generate_candidates
from .rerank import pick_best
from .translate import DEFAULT_MODEL, complete


@dataclass(frozen=True)
class ICL:
    window: int = 4


@dataclass(frozen=True)
class Advanced:
    window: int = 4
    source_window: int = 6
    candidates: int = 6
    glossary: bool = True
    refine: bool = False
    pool: list[tuple[str, str]] | None = None
    shots: int = 5


def _background(synopsis: str, prior: list[Cue], recent: deque[tuple[str, str]]) -> str:
    parts = [synopsis] if synopsis else []
    if prior:
        lines = "\n".join(c.text for c in prior)
        parts.append(f"Prior source lines (context only, do not translate):\n{lines}")
    if recent:
        pairs = "\n".join(f"{s} -> {t}" for s, t in recent)
        parts.append(
            f"Recent translated context (for consistency only, do not re-translate):\n{pairs}"
        )
    return "\n\n".join(parts)


def translate_cues(
    cues: list[Cue],
    target: str,
    strategy: ICL | Advanced,
    *,
    client: OpenAI,
    model: str = DEFAULT_MODEL,
    synopsis: str | None = None,
) -> list[Cue]:
    recent: deque[tuple[str, str]] = deque(maxlen=strategy.window)
    background = (synopsis or "").strip()
    register = prompts.REGISTER_NOTES.get(target)
    glossary = {}
    if isinstance(strategy, Advanced) and strategy.glossary:
        glossary = build_glossary(cues, synopsis, target, client=client, model=model)

    translations = []
    for i, cue in enumerate(cues):
        text = cue.text
        if isinstance(strategy, ICL):
            if recent:
                prompt = prompts.few_shot_prompt(text, target, list(recent), background)
            elif background:
                prompt = prompts.context_prompt(text, target, background)
            else:
                prompt = prompts.default_prompt(text, target)
            result = complete(client, prompt, model)
        else:
            prior = cues[max(0, i - strategy.source_window) : i]
            candidates = generate_candidates(
                text,
                target,
                context=_background(background, prior, recent),
                glossary=glossary,
                register=register,
                n=strategy.candidates,
                examples=retrieve(text, strategy.pool, strategy.shots) if strategy.pool else None,
                client=client,
                model=model,
            )
            if not candidates:
                raise ValueError(f"No candidate translations for cue {cue.index}")
            result = pick_best(text, candidates, target)
            if strategy.refine:
                result = (
                    postedit(text, result, target, register=register, client=client, model=model)
                    or result
                )
            result = enforce(result, glossary)
        if not result.strip():
            raise ValueError(f"Empty translation for cue {cue.index}")
        recent.append((text, result))
        translations.append(replace(cue, text=result))
    return translations
