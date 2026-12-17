"""Write an invented subtitle example and hand-written translations outside the source tree."""

import argparse
import json
from pathlib import Path

from wmt26.subtitle_io import Cue, write_srt


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("runs/demo"))
    root = parser.parse_args().out
    for folder in ("source", "expected", "manual"):
        (root / folder).mkdir(parents=True, exist_ok=True)
    lines = {
        "zh": ("去星港的船到了吗？", "还没到。再等五分钟吧。"),
        "en": ("Is the boat to Star Harbor here?", "Not yet. Let's wait five more minutes."),
        "id": ("Kapal ke Pelabuhan Bintang sudah tiba?", "Belum. Kita tunggu lima menit lagi."),
    }
    for lang, (first, second) in lines.items():
        folder = "source" if lang == "zh" else "expected"
        write_srt(
            [Cue(1, 1001, 4000, first), Cue(2, 4250, 7250, second)],
            root / folder / f"ferry_{lang}.srt",
        )
    metadata = {"album_title": "渡口", "video_title": "渡口_1", "album_desc": "两人在码头等船。"}
    (root / "source/ferry_metadata.json").write_text(
        json.dumps(metadata, ensure_ascii=False), encoding="utf-8"
    )
    (root / "manual/places.tsv").write_text(
        "zh\ten\tid\tcategory\tlicense\n星港\tStar Harbor\tPelabuhan Bintang\tplace\tApache-2.0\n",
        encoding="utf-8",
    )
    (root / "routes.tsv").write_text(
        "vid\tlang\tsources\nferry\ten\tdemo/out_icl/\nferry\tid\tdemo/out_p1/\n", encoding="utf-8"
    )
    print(f"Created {root}/source, expected translations, a glossary and a demo routing manifest.")


if __name__ == "__main__":
    main()
