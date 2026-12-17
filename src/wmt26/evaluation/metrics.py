"""Corpus metrics on aligned subtitle cues."""

import os
from typing import TYPE_CHECKING

from ..postprocessing import termdb

if TYPE_CHECKING:
    from ..postprocessing.termdb import TermDB


def term_recall(srcs: list[str], hyps: list[str], db: "TermDB", lang: str) -> float:
    """Fraction of required term-DB renderings that actually appear in the output."""
    req = hit = 0
    for s, h in zip(srcs, hyps):
        entries = db.match(s)
        req += termdb.required(entries, lang)
        hit += termdb.hits(h, entries, lang)
    return hit / req if req else 0.0


def score_bleu_chrf(hyps: list[str], refs: list[str]) -> tuple[float, float]:
    import sacrebleu

    bleu = sacrebleu.corpus_bleu(hyps, [refs]).score
    chrf = sacrebleu.corpus_chrf(hyps, [refs]).score
    return bleu, chrf


def score_comet(
    srcs: list[str], hyps: list[str], refs: list[str], model: str = "Unbabel/wmt22-comet-da"
) -> float:
    """Score aligned hypotheses against references using COMET."""
    from comet import download_model, load_from_checkpoint

    ckpt = load_from_checkpoint(download_model(model))
    data = [{"src": s, "mt": h, "ref": r} for s, h, r in zip(srcs, hyps, refs)]
    return ckpt.predict(
        data, batch_size=8, gpus=int(os.getenv("COMET_GPUS", "1")), progress_bar=False
    ).system_score


def score_chrf_pp(hyps: list[str], refs: list[str]) -> float:
    """chrF++ = chrF with word bigrams (word_order=2)."""
    import sacrebleu

    return sacrebleu.corpus_chrf(hyps, [refs], word_order=2).score
