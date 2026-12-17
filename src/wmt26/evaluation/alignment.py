"""Pair source and reference files and project subtitles onto the source timeline."""

import csv
import unicodedata
from pathlib import Path

from ..prompting.metadata import load_metadata
from ..subtitle_io import Cue


def normalize_key(title: str) -> str:
    return "".join(unicodedata.normalize("NFKC", title).replace(".mp4", "").split())


def reference_map(folder: Path) -> dict[tuple[str, str], Path]:
    mapping = {}
    csv_path = folder / "data.csv"
    if not csv_path.exists():
        return mapping
    with csv_path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            title = normalize_key(row["episode"])
            for column in ("EN Subtitle", "ID Subtitle"):
                filename = (row.get(column) or "").strip()
                for prefix, lang in (("[English]", "en"), ("[Indonesian]", "id")):
                    if filename.startswith(prefix):
                        mapping[title, lang] = folder / filename
    return mapping


def reference_for(
    src: Path, lang: str, folder: Path, mapping: dict[tuple[str, str], Path]
) -> Path | None:
    direct = folder / f"{src.stem.removesuffix('_zh')}_{lang}.srt"
    if direct.is_file():
        return direct
    meta = load_metadata(src) or {}
    return mapping.get((normalize_key(meta.get("video_title") or ""), lang))


def align_to_src(source: list[Cue], other: list[Cue]) -> list[str]:
    """Join all cues with positive time overlap, preserving source cue count."""
    return [
        " ".join(c.text for c in other if c.start_ms < s.end_ms and c.end_ms > s.start_ms)
        for s in source
    ]
