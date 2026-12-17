import csv
import json
import subprocess
import sys
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Thread
from zipfile import ZipFile

import pytest

from wmt26.inference.batch import plan
from wmt26.subtitle_io import parse_srt

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "7\n00:00:01,001 --> 00:00:02,002\n甲\n\n9\n00:00:02,002 --> 00:00:03,003\n乙\n"


def run(script, *args, check=True):
    return subprocess.run(
        [sys.executable, f"scripts/{script}.py", *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=check,
        timeout=30,
    )


@pytest.fixture
def local_server():
    calls = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            calls.append((self.path, body))
            prompt = body["messages"][0]["content"]
            output = "甲 -> Ari" if "proper nouns" in prompt else "Ari is here now."
            data = json.dumps(
                {
                    "id": "test",
                    "object": "chat.completion",
                    "created": 1,
                    "model": body["model"],
                    "choices": [
                        {
                            "index": 0,
                            "message": {"role": "assistant", "content": output},
                            "finish_reason": "stop",
                        }
                    ],
                }
            ).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}/v1", calls
        finally:
            server.shutdown()
            thread.join()


def test_hybrid_and_resume(tmp_path, local_server):
    url, calls = local_server
    source = tmp_path / "my_clip_zh.srt"
    source.write_text(SOURCE, encoding="utf-8")
    (tmp_path / "my_clip_metadata.json").write_text('[{"album_desc": "An island"}]')
    routes = tmp_path / "routes.tsv"
    routes.write_text(
        "vid\tlang\tsources\nmy_clip\ten\trun/out_icl/ | run/out_pe/\nmy_clip\tid\trun/out_p1/\n"
    )
    out = tmp_path / "out"
    args = [
        "@configs/hybrid.args",
        "--in",
        tmp_path,
        "--out",
        out,
        "--base-url",
        url,
        "--provenance",
        routes,
    ]
    run("translate", *args)
    for lang in ("en", "id"):
        result = parse_srt(out / f"my_clip_{lang}.srt")
        assert [(c.index, c.start_ms, c.end_ms, c.text) for c in result] == [
            (7, 1001, 2002, "Ari is here now."),
            (9, 2002, 3003, "Ari is here now."),
        ]
    assert all(path == "/v1/chat/completions" for path, _ in calls)
    assert all(body["model"] == "tencent/Hy-MT2-7B" and body["seed"] == 0 for _, body in calls)
    assert "An island" in calls[0][1]["messages"][0]["content"]
    assert [body["temperature"] for _, body in calls] == [0, 0, 0] + [
        0.6,
        0.7,
        0.8,
        0.9,
        1.0,
        1.1,
    ] * 2
    calls.clear()
    run("translate", *args)
    assert not calls
    (out / "my_clip_en.srt").write_text(SOURCE.split("\n\n")[0] + "\n")
    assert run("translate", *args, check=False).returncode != 0
    assert not calls


@pytest.mark.parametrize("sources", ["run/out_pe/", "run/out_icl/ | run/out_p1/", ""])
def test_unresolved_hybrid_route_fails_before_inference(tmp_path, sources):
    (tmp_path / "clip_zh.srt").touch()
    routes = tmp_path / "routes.tsv"
    routes.write_text(f"vid\tlang\tsources\nclip\ten\t{sources}\n")
    with pytest.raises(ValueError):
        plan(tmp_path, tmp_path / "out", ["en"], "hybrid", provenance=routes)


def test_verify_submission_rejects_a_changed_file(tmp_path):
    (tmp_path / "clip_zh.srt").write_text(SOURCE)
    routes = tmp_path / "routes.tsv"
    digest = sha256(SOURCE.encode()).hexdigest()
    routes.write_text(f"vid\tlang\tsources\tsha256\nclip\ten\tout_icl/ | run:out_pe/\t{digest}\n")
    archive = tmp_path / "example.zip"
    args = ["--src", tmp_path, "--zip", archive, "--provenance", routes]
    with ZipFile(archive, "w") as z:
        z.writestr("en/clip_en.srt", SOURCE)
    report = run("verify_submission", *args).stdout
    assert "Files verified: 1" in report and "also matches post-edit: 1" in report
    organizer = tmp_path / "organizer"
    (organizer / "en").mkdir(parents=True)
    copy = organizer / "en/clip_en.srt"
    copy.write_bytes(SOURCE.encode())
    assert (
        "Organizer copies verified: 1"
        in run("verify_submission", *args, "--organizer", organizer).stdout
    )
    copy.write_bytes(b"changed")
    assert run("verify_submission", *args, "--organizer", organizer, check=False).returncode != 0
    with ZipFile(archive, "w") as z:
        z.writestr("en/clip_en.srt", SOURCE + "\n")
    assert run("verify_submission", *args, check=False).returncode != 0


def test_evaluate_with_independently_segmented_references(tmp_path):
    ref = tmp_path / "refs"
    hyp = tmp_path / "hyp"
    ref.mkdir()
    hyp.mkdir()
    (tmp_path / "clip_zh.srt").write_text(SOURCE)
    (tmp_path / "clip_metadata.json").write_text('{"video_title":"Part， 1.mp4"}')
    (ref / "data.csv").write_text('episode,EN Subtitle,ID Subtitle\n"Part,1",[English] clip.srt,\n')
    (ref / "[English] clip.srt").write_text("1\n00:00:01,001 --> 00:00:03,003\nAri is here now.\n")
    (hyp / "clip_en.srt").write_text(
        SOURCE.replace("甲", "Ari is here now.").replace("乙", "Ari is here now.")
    )
    out = tmp_path / "scores.csv"
    run("evaluate", "--src", tmp_path, "--hyp", hyp, "--ref", ref, "--langs", "en", "--out", out)
    with out.open() as stream:
        rows = list(csv.DictReader(stream))
    assert [r["file"] for r in rows] == ["clip", "__ALL__"]
    assert rows[-1]["cues"] == "2"
    assert float(rows[-1]["chrfpp"]) == pytest.approx(100)
    assert rows[-1]["empty_ref"] == "0"
