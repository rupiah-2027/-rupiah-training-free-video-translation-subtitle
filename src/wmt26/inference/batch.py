"""Resolve one translation strategy per source video and target language."""

import csv
import re
from dataclasses import dataclass
from pathlib import Path

from openai import OpenAI

from ..postprocessing.postedit import postedit_cues
from ..postprocessing.termdb import TermDB
from ..prompting.metadata import synopsis_for_srt
from ..prompting.prompts import REGISTER_NOTES
from ..subtitle_io import parse_srt, write_srt
from .pipeline import ICL, Advanced, translate_cues


def run_names(sources: str) -> set[str]:
    """Run names may appear in directory paths, archive members or server-qualified paths."""
    return set(re.split(r"[/:\s|]+", sources))


def read_routes(path: Path) -> dict[tuple[str, str], str]:
    """Map the run directories recorded by trace_submission.py to translation modes."""
    routes = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\t")
        if not {"vid", "lang", "sources"}.issubset(reader.fieldnames or []):
            raise ValueError("Provenance TSV needs vid, lang and sources columns")
        for row in reader:
            key = (row["vid"], row["lang"])
            sources = run_names(row["sources"] or "")
            modes = [
                mode for run, mode in (("out_icl", "icl"), ("out_p1", "advanced")) if run in sources
            ]
            if len(modes) != 1 or key in routes:
                raise ValueError(f"Expected one unambiguous route for {key}")
            routes[key] = modes[0]
    return routes


@dataclass(frozen=True)
class Job:
    source: Path
    output: Path
    lang: str
    mode: str


def plan(
    source: Path,
    output: Path,
    langs: list[str],
    mode: str,
    *,
    provenance: Path | None = None,
    limit: int | None = None,
) -> list[Job]:
    sources = sorted(source.glob("*_zh.srt"))[:limit]
    if not sources:
        raise ValueError(f"No *_zh.srt files in {source}")
    routes = read_routes(provenance) if provenance else None
    jobs = []
    for path in sources:
        vid = path.stem.removesuffix("_zh")
        for lang in dict.fromkeys(langs):
            if mode == "hybrid":
                if not routes or (vid, lang) not in routes:
                    raise ValueError(f"Missing provenance for {vid} ({lang})")
                selected = routes[vid, lang]
            else:
                selected = mode
            jobs.append(Job(path, output / f"{vid}_{lang}.srt", lang, selected))
    return jobs


def run_job(
    job: Job,
    *,
    strategies: dict[str, ICL | Advanced],
    client: OpenAI,
    model: str,
    synopsis: str | None,
    terms: TermDB | None,
    overwrite: bool,
) -> str:
    cues = parse_srt(job.source)
    if job.output.exists() and not overwrite:
        existing = parse_srt(job.output)
        if len(existing) != len(cues) or any(
            (a.index, a.start_ms, a.end_ms) != (b.index, b.start_ms, b.end_ms) or not b.text.strip()
            for a, b in zip(cues, existing)
        ):
            raise ValueError(f"Invalid existing output {job.output}. Check it or use --overwrite.")
        return f"Skipped {job.output}"
    result = translate_cues(
        cues,
        job.lang,
        strategies[job.mode],
        client=client,
        model=model,
        synopsis=synopsis or synopsis_for_srt(job.source),
    )
    if terms is not None:
        result, _ = postedit_cues(
            cues,
            result,
            job.lang,
            terms,
            register=REGISTER_NOTES.get(job.lang),
            client=client,
            model=model,
        )
    write_srt(result, job.output)
    return f"Wrote {job.output} ({job.mode}, {len(result)} cues)"
