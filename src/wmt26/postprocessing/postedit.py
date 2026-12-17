"""Single-pass refinement and selective terminology edits."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from ..inference import rerank, translate
from ..prompting import prompts
from ..subtitle_io import Cue
from . import termdb
from .constraints import check_constraints

if TYPE_CHECKING:
    from openai import OpenAI

    from .termdb import Entry, TermDB


@dataclass
class PostEditStats:
    """Count edits before and after filtering."""

    cues: int = 0
    flagged: int = 0  # source line matched >=1 DB entry -> sent to the model
    edited: int = 0  # model came back with something different from the draft
    accepted: int = 0  # edit survived the gate and made it into the output


def postedit(
    src: str,
    hyp: str,
    target: str,
    *,
    register: str | None = None,
    terms: list[Entry] | None = None,
    client: OpenAI | None = None,
    model: str = translate.DEFAULT_MODEL,
    complete_fn: Callable[..., str] = translate.complete,
) -> str:
    """Return one refined translation. `complete_fn` injectable for CPU tests."""
    client = client or translate.make_client()
    prompt = prompts.postedit_prompt(src, hyp, target, register=register, terms=terms)
    return complete_fn(client, prompt, model)


def _accept(draft: str, edit: str, entries: list[Entry], target: str, duration_s: float) -> bool:
    """Keep the edit only if it doesn't regress on any free, deterministic check."""
    if rerank.is_offtarget(edit, target):
        return False  # leaked Han into a non-Chinese target
    if termdb.hits(edit, entries, target) < termdb.hits(draft, entries, target):
        return False  # dropped a required rendering the draft already had
    return len(check_constraints(edit, duration_s)) <= len(check_constraints(draft, duration_s))


def _qe_filter(
    src_cues: list[Cue],
    hyp_cues: list[Cue],
    pending: list[tuple[int, str]],
    score_fn: Callable[..., list[float]],
) -> list[tuple[int, str]]:
    """Drop edits scoring below their draft. One batched call for the episode."""
    srcs = [src_cues[i].text for i, _ in pending]
    scores = score_fn(
        srcs + srcs,
        [hyp_cues[i].text for i, _ in pending] + [e for _, e in pending],
    )
    n = len(pending)
    return [p for p, drafted, edited in zip(pending, scores[:n], scores[n:]) if edited >= drafted]


def postedit_cues(
    src_cues: list[Cue],
    hyp_cues: list[Cue],
    target: str,
    db: TermDB,
    *,
    register: str | None = None,
    qe_gate: bool = False,
    client: OpenAI | None = None,
    model: str = translate.DEFAULT_MODEL,
    complete_fn: Callable[..., str] = translate.complete,
    score_fn: Callable[..., list[float]] = rerank.qe_scores,
) -> tuple[list[Cue], PostEditStats]:
    """Selectively post-edit `hyp_cues` using terms matched in `src_cues`."""
    if len(src_cues) != len(hyp_cues):
        raise ValueError(
            f"cue count mismatch: {len(src_cues)} source vs {len(hyp_cues)} draft. "
            "Use a draft with one cue per source cue."
        )

    client = client or translate.make_client()
    stats = PostEditStats(cues=len(hyp_cues))
    pending: list[tuple[int, str]] = []

    for i, (s, h) in enumerate(zip(src_cues, hyp_cues)):
        entries = db.match(s.text)
        if not entries:
            continue
        stats.flagged += 1
        edit = (
            postedit(
                s.text,
                h.text,
                target,
                register=register,
                terms=entries,
                client=client,
                model=model,
                complete_fn=complete_fn,
            )
            or ""
        ).strip()
        if not edit or edit == h.text:
            continue
        stats.edited += 1
        if _accept(h.text, edit, entries, target, h.duration_s):
            pending.append((i, edit))

    if qe_gate and pending:
        pending = _qe_filter(src_cues, hyp_cues, pending, score_fn)

    out = [Cue(h.index, h.start_ms, h.end_ms, h.text) for h in hyp_cues]
    for i, edit in pending:
        out[i].text = edit
    stats.accepted = len(pending)
    return out, stats
