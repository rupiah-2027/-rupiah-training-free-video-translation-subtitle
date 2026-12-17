"""Summarize the organizers' preliminary final_score records without exporting any row data."""

import argparse
import hashlib
import json
import math
import random
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean, pstdev

SOURCE_SHA256 = "80f372d58ee6a3132bb2d9a4f7ce9088385bf03f6172533446fe016a44c73fe1"
TEAM = "rupiah"
LANGUAGES = ("en", "id")
RESAMPLES = 10_000
SEED = 0


def load_scores(raw: bytes):
    scores = defaultdict(dict)
    sources = Counter()
    for number, line in enumerate(raw.splitlines(), 1):
        if not line.strip():
            continue
        row = json.loads(line)
        lang = row["lang"]
        if lang not in LANGUAGES:
            continue
        team, video, value = row["team"], row["vid"], row["final_score"]
        if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 100:
            raise ValueError(f"Invalid final_score on line {number}")
        if video in scores[lang, team]:
            raise ValueError(f"Duplicate language, team and video on line {number}")
        scores[lang, team][video] = value
        if team == TEAM:
            source = row["score_source"]
            if source not in ("human_corrected", "ai_fallback"):
                raise ValueError(f"Unknown score source on line {number}")
            sources[lang, source] += 1
    return scores, sources


def paired_interval(a: dict, b: dict, rng: random.Random):
    shared = sorted(a.keys() & b.keys())
    if not shared:
        raise ValueError("Cannot compare teams without shared videos")
    differences = [a[video] - b[video] for video in shared]
    draws = sorted(mean(rng.choices(differences, k=len(shared))) for _ in range(RESAMPLES))
    tail = RESAMPLES // 40
    return len(shared), mean(differences), draws[tail - 1], draws[RESAMPLES - tail - 1]


def summarize(raw: bytes) -> str:
    scores, sources = load_scores(raw)
    rng = random.Random(SEED)
    totals = [
        "| Target | Videos | Mean | Population SD | Rank | Human-corrected | AI fallback |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    comparisons = [
        "| Target | Other team | Shared videos | Mean difference | Paired 95% interval |",
        "| --- | --- | ---: | ---: | ---: |",
    ]
    for lang in LANGUAGES:
        ours = scores.get((lang, TEAM))
        if not ours:
            raise ValueError(f"Missing {TEAM} scores for {lang}")
        means = {t: mean(v.values()) for (language, t), v in scores.items() if language == lang}
        rank = 1 + sum(value > means[TEAM] for value in means.values())
        totals.append(
            f"| {lang} | {len(ours)} | {means[TEAM]:.2f} | {pstdev(ours.values()):.2f} | "
            f"{rank}/{len(means)} | {sources[lang, 'human_corrected']} | {sources[lang, 'ai_fallback']} |"
        )
        for team in sorted(means, key=lambda t: (-means[t], t)):
            if team == TEAM:
                continue
            n, delta, low, high = paired_interval(ours, scores[lang, team], rng)
            comparisons.append(
                f"| {lang} | {team} | {n} | {delta:+.2f} | [{low:+.2f}, {high:+.2f}] |"
            )
    return "\n".join([*totals, "", *comparisons])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scores", type=Path, help="Organizer JSONL file")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify the pinned input and both tables in docs/results.md",
    )
    args = parser.parse_args()
    raw = args.scores.read_bytes()
    if args.check and hashlib.sha256(raw).hexdigest() != SOURCE_SHA256:
        parser.error("Input differs from the preliminary organizer file at revision 5bed31c")
    try:
        tables = summarize(raw)
    except (ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))
    if args.check:
        doc = Path(__file__).resolve().parents[1] / "docs/results.md"
        if tables not in doc.read_text(encoding="utf-8"):
            parser.error("Recomputed tables differ from docs/results.md")
    print(tables)


if __name__ == "__main__":
    main()
