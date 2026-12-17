"""Build a private JSONL glossary for --termdb from local dictionaries and TSVs."""

import argparse
import gzip
import shutil
import urllib.request
from pathlib import Path
from tempfile import TemporaryDirectory

from wmt26.inference import translate
from wmt26.postprocessing import termdb_build as builder

CEDICT_URL = "https://www.mdbg.net/chinese/export/cedict/cedict_1_0_ts_utf-8_mdbg.txt.gz"


def fetch_cedict(folder: Path) -> None:
    dest = folder / "cedict.txt"
    if dest.exists():
        return
    folder.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=folder) as temp:
        partial = Path(temp) / dest.name
        with (
            urllib.request.urlopen(CEDICT_URL, timeout=60) as response,
            gzip.GzipFile(fileobj=response) as contents,
            partial.open("wb") as output,
        ):
            shutil.copyfileobj(contents, output)
        partial.replace(dest)


def collect_sources(raw: Path, manual: Path):
    if (raw / "cedict.txt").is_file():
        yield builder.parse_cedict(raw / "cedict.txt", "en", "CC-CEDICT", "CC-BY-SA-4.0")
    if (raw / "cidict.txt").is_file():
        yield builder.parse_cedict(raw / "cidict.txt", "id", "CC-CIDICT", "unknown")
    if (raw / "idiomkb.json").is_file():
        yield builder.parse_idiomkb(raw / "idiomkb.json")
    if (raw / "petci.tsv").is_file():
        yield builder.parse_petci(raw / "petci.tsv")
    for path in sorted(manual.glob("*.tsv")):
        yield builder.parse_manual(path)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=Path("data/terms/raw"))
    parser.add_argument("--manual", type=Path, default=Path("data/terms/manual"))
    parser.add_argument("--out", type=Path, default=Path("data/termdb.jsonl"))
    parser.add_argument("--fetch", action="store_true", help="Download CC-CEDICT if absent")
    parser.add_argument(
        "--attested", type=Path, help="Keep only terms found in this *_zh.srt directory"
    )
    parser.add_argument(
        "--exclude-nc", action="store_true", help="Omit terms with noncommercial source labels"
    )
    parser.add_argument(
        "--enrich", action="store_true", help="Use local inference to fill missing fields"
    )
    parser.add_argument("--model", default=translate.DEFAULT_MODEL)
    parser.add_argument("--base-url", default=translate.DEFAULT_BASE_URL)
    args = parser.parse_args()
    if args.fetch:
        fetch_cedict(args.raw)
    try:
        entries = builder.merge(*collect_sources(args.raw, args.manual))
        if not entries:
            parser.error("No glossary entries found. Check --manual and --raw.")
        if args.exclude_nc:
            entries = [entry for entry in entries if not builder.noncommercial(entry)]
        entries = builder.filter_entries(entries, tests_dir=args.attested)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    if args.enrich:
        with translate.make_client(args.base_url) as client:
            builder.enrich(entries, client=client, model=args.model)
    entries, report = builder.qc(entries)
    if not entries:
        parser.error(
            "No usable terms after filtering. Check categories, translations and source matches."
        )
    builder.emit(entries, args.out)
    print(f"Wrote {report['kept']} terms to {args.out}. License labels: {report['license']}")


if __name__ == "__main__":
    main()
