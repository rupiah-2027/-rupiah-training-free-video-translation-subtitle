"""Read and write SubRip cues without sorting, renumbering or rounding timestamps."""

from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

import srt

MS = timedelta(milliseconds=1)


@dataclass
class Cue:
    index: int
    start_ms: int
    end_ms: int
    text: str

    @property
    def duration_s(self) -> float:
        return (self.end_ms - self.start_ms) / 1000

    @property
    def line_count(self) -> int:
        return self.text.count("\n") + 1


def parse_srt(path: str | Path) -> list[Cue]:
    subtitles = srt.parse(Path(path).read_text(encoding="utf-8-sig"))
    cues = [
        Cue(sub.index if sub.index is not None else i, sub.start // MS, sub.end // MS, sub.content)
        for i, sub in enumerate(subtitles, 1)
    ]
    if not cues:
        raise ValueError(f"No cues in {path}")
    return cues


def write_srt(cues: list[Cue], path: str | Path) -> None:
    path = Path(path)
    contents = srt.compose(
        (srt.Subtitle(c.index, c.start_ms * MS, c.end_ms * MS, c.text) for c in cues),
        reindex=False,
    )
    with TemporaryDirectory(dir=path.parent) as folder:
        tmp = Path(folder) / path.name
        tmp.write_text(contents, encoding="utf-8")
        tmp.replace(path)
