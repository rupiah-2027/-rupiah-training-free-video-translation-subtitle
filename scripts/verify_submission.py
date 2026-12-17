"""Check a private submission ZIP against its provenance and Chinese source cues."""

import argparse
import csv
from collections import Counter
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

import srt

from wmt26.inference.batch import read_routes
from wmt26.subtitle_io import MS


def verify(source: Path, submission: Path, provenance: Path) -> None:
    routes = read_routes(provenance)
    with provenance.open(encoding="utf-8-sig", newline="") as stream:
        expected = {
            f"{row['vid']}_{row['lang']}.srt": row["sha256"]
            for row in csv.DictReader(stream, delimiter="\t")
        }
    if not expected:
        raise ValueError("Empty provenance manifest")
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
    for (lang, route), count in sorted(counts.items()):
        print(f"{lang} {route}: {count}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--src", type=Path, required=True)
    parser.add_argument("--zip", type=Path, required=True)
    parser.add_argument("--provenance", type=Path, required=True)
    args = parser.parse_args()
    verify(args.src, args.zip, args.provenance)
