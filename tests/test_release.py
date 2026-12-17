import json
import subprocess
import sys
from pathlib import Path

import pytest

from wmt26.postprocessing import termdb
from wmt26.prompting.metadata import synopsis_for_srt
from wmt26.subtitle_io import parse_srt

ROOT = Path(__file__).resolve().parents[1]


def run(*args, check=True):
    return subprocess.run(
        [sys.executable, *args], cwd=ROOT, check=check, capture_output=True, text=True, timeout=30
    )


def test_offline_example(tmp_path):
    run("examples/make_demo.py", "--out", tmp_path)
    src = tmp_path / "source"
    source = parse_srt(src / "ferry_zh.srt")
    assert "渡口" in synopsis_for_srt(src / "ferry_zh.srt")
    for lang in ("en", "id"):
        expected = parse_srt(tmp_path / f"expected/ferry_{lang}.srt")
        assert [(c.index, c.start_ms, c.end_ms) for c in source] == [
            (c.index, c.start_ms, c.end_ms) for c in expected
        ]
    output = tmp_path / "terms.jsonl"
    build = [
        "scripts/build_termdb.py",
        "--raw",
        tmp_path / "raw",
        "--manual",
        tmp_path / "manual",
        "--attested",
        src,
        "--out",
        output,
    ]
    run(*build)
    first = output.read_bytes()
    run(*build)
    assert output.read_bytes() == first
    (entry,) = termdb.load(output).match(source[0].text)
    assert entry.equivalents == {"en": ["Star Harbor"], "id": ["Pelabuhan Bintang"]}
    report = run(
        "scripts/translate.py",
        "@configs/hybrid.args",
        "--in",
        src,
        "--out",
        tmp_path / "hyp",
        "--provenance",
        tmp_path / "routes.tsv",
        "--dry-run",
    )
    assert "en icl: 1" in report.stdout and "id advanced: 1" in report.stdout
    assert not (tmp_path / "hyp").exists()
    (tmp_path / "raw").mkdir()
    (tmp_path / "raw/petci.tsv").write_text("星港\tOther\n", encoding="utf-8")
    assert run(*build, "--exclude-nc", check=False).returncode != 0
    assert output.read_bytes() == first


def test_organizer_summary_pairs_by_video_and_excludes_private_text(tmp_path):
    path = tmp_path / "scores.jsonl"
    rows = [
        {
            "team": team,
            "lang": lang,
            "vid": vid,
            "final_score": score,
            "score_source": "ai_fallback" if vid == "b" else "human_corrected",
            "first_source_subtitle": "PRIVATE EXAMPLE",
        }
        for lang in ("en", "id")
        for team, vid, score in (
            ("rupiah", "a", 80),
            ("rupiah", "b", 60),
            ("other", "b", 55),
            ("other", "a", 75),
            ("other", "c", 0),
        )
    ]
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    report = run("scripts/summarize_results.py", path).stdout
    assert "| en | 2 | 70.00 | 10.00 | 1/2 | 1 | 1 |" in report
    assert "| id | other | 2 | +5.00 | [+5.00, +5.00] |" in report
    assert "PRIVATE EXAMPLE" not in report
    assert run("scripts/summarize_results.py", path, "--check", check=False).returncode != 0
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(rows[0]) + "\n")
    assert "Duplicate" in run("scripts/summarize_results.py", path, check=False).stderr


@pytest.mark.parametrize("bad", [101, "85", None, float("nan")])
def test_invalid_scores_fail(tmp_path, bad):
    path = tmp_path / "scores.jsonl"
    path.write_text(json.dumps({"team": "rupiah", "lang": "en", "vid": "x", "final_score": bad}))
    assert "Invalid final_score" in run("scripts/summarize_results.py", path, check=False).stderr
