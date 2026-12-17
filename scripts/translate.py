"""Translate Chinese SRT files through a local vLLM server."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from wmt26.inference.batch import Job, plan, run_job
from wmt26.inference.pipeline import ICL, Advanced
from wmt26.inference.translate import DEFAULT_BASE_URL, DEFAULT_MODEL, make_client
from wmt26.postprocessing import termdb
from wmt26.prompting.fewshot import load_pool
from wmt26.prompting.prompts import LANG_NAMES


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, fromfile_prefix_chars="@")
    parser.add_argument("--in", dest="source", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--langs", nargs="+", choices=LANG_NAMES, default=["en", "id"])
    parser.add_argument("--mode", choices=["icl", "advanced", "hybrid"], default="icl")
    parser.add_argument(
        "--window", type=int, default=4, help="Recent translations (0 for zero-shot in ICL mode)"
    )
    parser.add_argument("--provenance", type=Path, help="Private routing TSV for hybrid mode")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL)
    parser.add_argument("--synopsis", help="Override each episode's metadata")
    parser.add_argument("--workers", type=int, default=1, help="Parallel ICL jobs")
    parser.add_argument("--limit", type=int, help="Take the first N videos by filename")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument(
        "--dry-run", action="store_true", help="Check routing without inference or writes"
    )
    parser.add_argument(
        "--termdb", type=Path, help="Selectively edit terminology after translation"
    )
    advanced = parser.add_argument_group("advanced pipeline")
    advanced.add_argument(
        "--n", type=int, choices=range(1, 7), default=6, help="Candidates per cue"
    )
    advanced.add_argument("--no-glossary", action="store_true")
    advanced.add_argument(
        "--postedit", action="store_true", help="Refine every selected candidate once"
    )
    advanced.add_argument(
        "--fewshot-pool", type=Path, help="Chinese and target pairs in a local TSV"
    )
    advanced.add_argument("--shots", type=int, default=5)
    args = parser.parse_args()
    if (
        args.window < 0
        or args.workers < 1
        or args.shots < 0
        or (args.limit is not None and args.limit < 1)
    ):
        parser.error("Windows and shots must be nonnegative. Workers and limit must be positive.")
    if (args.mode == "hybrid") != bool(args.provenance):
        parser.error("Use --mode hybrid and --provenance together")
    if args.mode == "icl" and (
        args.fewshot_pool or args.postedit or args.no_glossary or args.n != 6
    ):
        parser.error("Candidate options require --mode advanced or hybrid")
    if args.fewshot_pool and len(args.langs) != 1:
        parser.error("Supply a separate --fewshot-pool for each target language")
    if args.termdb and args.postedit:
        parser.error("Choose one edit pass: --termdb or --postedit")
    if args.mode != "icl" and args.workers != 1:
        parser.error("Advanced and hybrid runs use one worker for the shared QE model")
    try:
        jobs = plan(
            args.source,
            args.out,
            args.langs,
            args.mode,
            provenance=args.provenance,
            limit=args.limit,
        )
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    for (lang, mode), count in sorted(Counter((job.lang, job.mode) for job in jobs).items()):
        print(f"{lang} {mode}: {count} videos")
    if args.dry_run:
        return
    strategies = {
        "icl": ICL(window=args.window),
        "advanced": Advanced(
            window=args.window,
            candidates=args.n,
            glossary=not args.no_glossary,
            refine=args.postedit,
            shots=args.shots,
            pool=load_pool(args.fewshot_pool) if args.fewshot_pool else None,
        ),
    }
    terms = termdb.load(args.termdb) if args.termdb else None
    args.out.mkdir(parents=True, exist_ok=True)
    with make_client(args.base_url) as client:

        def translate(job: Job) -> str:
            return run_job(
                job,
                strategies=strategies,
                client=client,
                model=args.model,
                synopsis=args.synopsis,
                terms=terms,
                overwrite=args.overwrite,
            )

        if args.workers == 1:
            for job in jobs:
                print(translate(job), flush=True)
        else:
            with ThreadPoolExecutor(max_workers=args.workers) as pool:
                for message in pool.map(translate, jobs):
                    print(message, flush=True)


if __name__ == "__main__":
    main()
