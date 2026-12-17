"""Filter source-language leakage and rank with CometKiwi."""

from __future__ import annotations

import os
import re
from collections.abc import Callable
from functools import lru_cache

_HAN_RE = re.compile(r"[一-鿿]")


@lru_cache(maxsize=2)
def _load_kiwi(model: str):
    """Reuse the CometKiwi checkpoint across cues."""
    try:
        from comet import download_model, load_from_checkpoint
    except ModuleNotFoundError as exc:
        raise RuntimeError("CometKiwi requires `uv run --extra neural ...`") from exc

    return load_from_checkpoint(download_model(model))


def qe_scores(
    srcs: list[str], mts: list[str], model: str = "Unbabel/wmt22-cometkiwi-da"
) -> list[float]:
    """Per-segment CometKiwi scores for aligned (src, mt) pairs."""
    ckpt = _load_kiwi(model)
    data = [{"src": s, "mt": m} for s, m in zip(srcs, mts)]
    return list(
        ckpt.predict(
            data,
            batch_size=8,
            gpus=int(os.getenv("COMET_GPUS", "1")),
            progress_bar=False,
            num_workers=0,
        ).scores
    )


def is_offtarget(text: str, target: str) -> bool:
    """True if `text` leaked Chinese into a non-Chinese target."""
    return not str(target).startswith("zh") and bool(_HAN_RE.search(text))


def offtarget_filter(cands: list[str], target: str) -> list[str]:
    """Drop candidates with leaked Chinese for non-Chinese targets."""
    kept = [c for c in cands if not is_offtarget(c, target)]
    return kept or cands


def pick_best(
    src: str,
    cands: list[str],
    target: str,
    *,
    score_fn: Callable[[list[str], list[str]], list[float]] = qe_scores,
) -> str:
    """Off-target filter -> QE score -> argmax. `score_fn` injectable for tests."""
    cands = offtarget_filter(cands, target)
    if len(cands) == 1:
        return cands[0]
    scores = score_fn([src] * len(cands), cands)
    return max(zip(scores, cands), key=lambda sc: sc[0])[1]
