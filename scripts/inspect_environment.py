"""Report selected package versions and optional public model metadata."""

import argparse
import json
import tomllib
import urllib.request
from pathlib import Path

PACKAGES = (
    "vllm",
    "torch",
    "openai",
    "transformers",
    "unbabel-comet",
    "sacrebleu",
    "srt",
    "huggingface-hub",
)
TRANSLATOR = "tencent/Hy-MT2-7B"
REVISIONS = {
    TRANSLATOR: "125aa8a93ef1467be31637a92d434fe3fb78e15f",
    "Unbabel/wmt22-cometkiwi-da": "1ad785194e391eebc6c53e2d0776cada8f83179a",
    "Unbabel/wmt22-comet-da": "2760a223ac957f30acfb18c8aa649b01cf1d75f2",
}


def versions(path: Path) -> dict[str, str]:
    lock = tomllib.loads(path.read_text(encoding="utf-8"))
    return {
        name: ", ".join(sorted({p["version"] for p in lock["package"] if p["name"] == name}))
        or "separate"
        for name in PACKAGES
    }


def public_json(path: str) -> dict:
    with urllib.request.urlopen(f"https://huggingface.co/{path}", timeout=30) as response:
        return json.load(response)


def estimate_scorer(config: dict, input_vectors: int) -> int:
    """XLM-R encoder without pooling, plus the two hidden layers and scalar output."""
    h, f = config["hidden_size"], config["intermediate_size"]
    embeddings = h * (
        config["vocab_size"] + config["max_position_embeddings"] + config["type_vocab_size"] + 2
    )
    layer = 4 * h * h + 2 * h * f + 9 * h + f
    head = (input_vectors * h + 1) * 3072 + (3072 + 1) * 1024 + 1025
    return embeddings + layer * config["num_hidden_layers"] + head


def report_models() -> None:
    encoders = {
        "Unbabel/wmt22-cometkiwi-da": (
            "microsoft/infoxlm-large",
            "d616d637f0720deda963cebbfc630657d2b7d3ae",
            1,
        ),
        "Unbabel/wmt22-comet-da": (
            "FacebookAI/xlm-roberta-large",
            "c23d21b0620b635a76227c604d44e43a9f0ee389",
            6,
        ),
    }
    for name, revision in REVISIONS.items():
        info = public_json(f"api/models/{name}/revision/{revision}")
        if name == TRANSLATOR:
            size = f"{info['safetensors']['total']:,} parameters (Hub)"
        else:
            repo, sha, vectors = encoders[name]
            config = public_json(f"{repo}/raw/{sha}/config.json")
            size = f"~{estimate_scorer(config, vectors) / 1e6:.0f}M parameters (estimate)"
        print(f"{name} @ {revision}: {info['cardData']['license']}, gated={info['gated']}, {size}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--historical", type=Path, nargs="+", help="Compare archived uv.lock files")
    parser.add_argument(
        "--models",
        action="store_true",
        help="Query only the pinned public Hub metadata and configs",
    )
    args = parser.parse_args()
    current = versions(Path(__file__).resolve().parents[1] / "uv.lock")
    previous = [versions(path) for path in args.historical or []]
    if any(old != previous[0] for old in previous):
        parser.error("Historical locks disagree. Inspect them individually.")
    for name in PACKAGES:
        prefix = f"{previous[0][name]} -> " if previous else ""
        print(f"{name}: {prefix}{current[name]}")
    if args.models:
        report_models()


if __name__ == "__main__":
    main()
