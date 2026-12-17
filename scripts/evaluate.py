"""Score translated subtitles against local references by language."""

import argparse
import csv
from pathlib import Path
from statistics import mean

from wmt26.evaluation.alignment import align_to_src, reference_for, reference_map
from wmt26.evaluation.metrics import score_bleu_chrf, score_chrf_pp, score_comet, term_recall
from wmt26.inference.rerank import qe_scores
from wmt26.postprocessing import termdb
from wmt26.postprocessing.constraints import violation_rate
from wmt26.prompting.prompts import LANG_NAMES
from wmt26.subtitle_io import parse_srt


def scores(lang: str, name: str, hyps: list[str], refs: list[str]) -> dict:
    bleu, chrf = score_bleu_chrf(hyps, refs)
    return {
        "lang": lang,
        "file": name,
        "cues": len(hyps),
        "bleu": bleu,
        "chrf": chrf,
        "chrfpp": score_chrf_pp(hyps, refs),
        "empty_ref": sum(not text.strip() for text in refs),
        "empty_hyp": sum(not text.strip() for text in hyps),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--src", type=Path, required=True)
    parser.add_argument("--hyp", type=Path, required=True)
    parser.add_argument("--ref", type=Path, required=True)
    parser.add_argument("--langs", nargs="+", choices=LANG_NAMES, default=["en", "id"])
    parser.add_argument("--neural", action="store_true", help="Also score COMET and CometKiwi")
    parser.add_argument("--termdb", type=Path, help="Also compute terminology recall")
    parser.add_argument("--out", type=Path, help="Write a CSV with video and corpus scores")
    args = parser.parse_args()
    mapping = reference_map(args.ref)
    terms = termdb.load(args.termdb) if args.termdb else None
    sources = sorted(args.src.glob("*_zh.srt"))
    rows = []
    for lang in args.langs:
        srcs, hyps, refs, predicted = [], [], [], []
        matched = 0
        for source in sources:
            vid = source.stem.removesuffix("_zh")
            ref_path = reference_for(source, lang, args.ref, mapping)
            if ref_path is None:
                continue
            hyp_path = args.hyp / f"{vid}_{lang}.srt"
            if not hyp_path.is_file():
                parser.error(f"Missing hypothesis for a referenced video: {hyp_path}")
            if hyp_path.samefile(ref_path):
                parser.error("Hypothesis and reference point to the same file")
            src = parse_srt(source)
            hyp = parse_srt(hyp_path)
            translations = align_to_src(src, hyp)
            references = align_to_src(src, parse_srt(ref_path))
            if not any(references) or not any(translations):
                parser.error(f"No overlap with source timestamps for {vid} ({lang})")
            rows.append(
                scores(lang, vid, translations, references)
                | {"violation_rate": violation_rate(hyp)}
            )
            srcs.extend(c.text for c in src)
            hyps.extend(translations)
            refs.extend(references)
            predicted.extend(hyp)
            matched += 1
        if not matched:
            parser.error(f"No source and reference pairs for {lang}")
        summary = scores(lang, "__ALL__", hyps, refs)
        summary["violation_rate"] = violation_rate(predicted)
        if terms is not None:
            summary["term_recall"] = term_recall(srcs, hyps, terms, lang)
        if args.neural:
            summary["comet"] = score_comet(srcs, hyps, refs)
            summary["cometkiwi"] = mean(qe_scores(srcs, hyps))
        rows.append(summary)
        print(f"{lang}: {matched}/{len(sources)} videos with references")
        print(
            " ".join(
                f"{k}={v:.5f}" if isinstance(v, float) else f"{k}={v}" for k, v in summary.items()
            )
        )
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with args.out.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[-1]))
            writer.writeheader()
            writer.writerows(rows)


if __name__ == "__main__":
    main()
