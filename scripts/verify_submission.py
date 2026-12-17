"""Check a private submission ZIP against its provenance and Chinese source cues."""

import argparse
import csv
from collections import Counter
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

import srt

from wmt26.inference.batch import read_routes, run_names
from wmt26.subtitle_io import MS


def verify(source: Path, submission: Path, provenance: Path, organizer: Path | None = None) -> None:
    routes = read_routes(provenance)
    with provenance.open(encoding="utf-8-sig", newline="") as stream:
        records = list(csv.DictReader(stream, delimiter="\t"))
    expected = {f"{row['vid']}_{row['lang']}.srt": row["sha256"] for row in records}
    if not expected:
        raise ValueError("Empty provenance manifest")
    if organizer is not None:
        copies = {
            p.relative_to(organizer): sha256(p.read_bytes()).hexdigest()
            for p in organizer.glob("*/*.srt")
        }
        expected_copies = {
            Path(r["lang"]) / f"{r['vid']}_{r['lang']}.srt": r["sha256"] for r in records
        }
        if copies != expected_copies:
            raise ValueError("Organizer copies differ from the submission manifest")
        print(f"Organizer copies verified: {len(copies)}")
    shifted = 0
    with ZipFile(submission) as archive:
        for member in archive.infolist():
            name = Path(member.filename).name
            if not name.endswith(".srt"):
                continue
            raw = archive.read(member)
            if sha256(raw).hexdigest() != expected.pop(name, None):
                raise ValueError(f"Unexpected, duplicate or modified file: {name}")
            vid = Path(name).stem.rsplit("_", 1)[0]
            original = (source / f"{vid}_zh.srt").read_text(encoding="utf-8-sig")
            pairs = zip(srt.parse(original), srt.parse(raw.decode("utf-8-sig")), strict=True)
            for src, hyp in pairs:
                if src.index != hyp.index:
                    raise ValueError(f"Cue index mismatch in {name}")
                for before, after in ((src.start, hyp.start), (src.end, hyp.end)):
                    if before != after:
                        if int(before.total_seconds() * 1000) != after // MS:
                            raise ValueError(f"Unexpected timestamp change in {name}")
                        shifted += 1
    if expected:
        raise ValueError(f"{len(expected)} files missing from submission")
    print(f"Files verified: {len(routes)}. Timestamps affected by legacy rounding: {shifted}")
    counts = Counter((lang, route) for (_, lang), route in routes.items())
    overlaps = Counter(
        (r["lang"], routes[r["vid"], r["lang"]])
        for r in records
        if run_names(r["sources"]) & {"out_pe", "out_p1_pe"}
    )
    for (lang, route), count in sorted(counts.items()):
        print(f"{lang} {route}: {count}, also matches post-edit: {overlaps[lang, route]}")
    pairs = Counter(
        (route, routes[video, "id"])
        for (video, lang), route in routes.items()
        if lang == "en" and (video, "id") in routes
    )
    for (en, indonesian), count in sorted(pairs.items()):
        print(f"en={en}, id={indonesian}: {count} videos")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--src", type=Path, required=True)
    parser.add_argument("--zip", type=Path, required=True)
    parser.add_argument("--provenance", type=Path, required=True)
    parser.add_argument(
        "--organizer", type=Path, help="Optional organizer copy with language subdirectories"
    )
    args = parser.parse_args()
    verify(args.src, args.zip, args.provenance, args.organizer)
