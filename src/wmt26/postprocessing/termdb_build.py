"""Build terminology for optional post-editing from local dictionaries."""

from __future__ import annotations

import csv
import json
import re
from collections.abc import Callable, Iterable
from copy import deepcopy
from pathlib import Path

from ..inference import translate
from ..subtitle_io import parse_srt
from . import termdb

_CEDICT_RE = re.compile(r"^(\S+)\s+(\S+)\s+\[([^\]]*)\]\s+/(.+)/\s*$")

_IDIOM_MARKER = "(idiom"

LIST_SEP = ";"  # multi-value cells in manual TSVs / LLM replies


def _split(cell: str) -> list[str]:
    return [x.strip() for x in (cell or "").split(LIST_SEP) if x.strip()]


def parse_cedict(path: str | Path, lang: str, source: str, license: str) -> list[dict]:
    """Read simplified headwords and translations from CC-CEDICT or CC-CIDICT."""
    out: list[dict] = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        m = _CEDICT_RE.match(line)
        if not m:
            continue
        _trad, simp, _pinyin, defs = m.groups()
        glosses = [g.strip() for g in defs.split("/") if g.strip()]
        if not glosses:
            continue
        entry = {
            "zh": simp,
            "equivalents": {lang: glosses},
            "provenance": [source],
            "license": license,
        }
        if any(_IDIOM_MARKER in g for g in glosses):
            entry["category"] = "chengyu"
        out.append(entry)
    return out


def parse_idiomkb(path: str | Path) -> list[dict]:
    """Read IdiomKB figurative meanings."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    rows = data.values() if isinstance(data, dict) else data
    out: list[dict] = []
    for r in rows:
        zh = (r.get("idiom") or r.get("zh") or "").strip()
        meaning = (r.get("en_meaning") or "").strip()
        if not zh:
            continue
        out.append(
            {
                "zh": zh,
                "meaning_en": meaning,
                "category": "chengyu",
                "provenance": ["IdiomKB"],
                "license": "unknown",
                "confidence": "llm",
            }
        )
    return out


def parse_petci(path: str | Path) -> list[dict]:
    """Read tab-separated headwords and semicolon-separated PETCI translations."""
    out: list[dict] = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        zh, sep, en = line.partition("\t")
        if not sep or not zh.strip():
            continue
        eqs = _split(en)
        if not eqs:
            continue
        out.append(
            {
                "zh": zh.strip(),
                "equivalents": {"en": eqs},
                "category": "chengyu",
                "provenance": ["PETCI"],
                "license": "CC-BY-NC-SA-4.0",
            }
        )
    return out


def parse_manual(path: str | Path) -> list[dict]:
    """Read a UTF-8 manual glossary with a header row."""
    out: list[dict] = []
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, delimiter="\t")
        if "zh" not in (reader.fieldnames or []):
            raise ValueError(f"{path}: expected a zh column")
        for row in reader:
            zh = (row.get("zh") or "").strip()
            if not zh:
                continue
            eqs = {
                lang: _split(row.get(lang, ""))
                for lang in ("en", "id")
                if _split(row.get(lang, ""))
            }
            out.append(
                {
                    "zh": zh,
                    "meaning_en": (row.get("meaning_en") or "").strip(),
                    "equivalents": eqs,
                    "avoid": _split(row.get("avoid", "")),
                    "register": (row.get("register") or "").strip() or "neutral",
                    "category": (row.get("category") or "").strip(),
                    "provenance": [f"manual:{Path(path).stem}"],
                    "license": (row.get("license") or "").strip() or "unknown",
                    "confidence": "manual",
                }
            )
    return out


def merge(*groups: Iterable[dict]) -> list[dict]:
    """Combine sources by headword while retaining provenance and license labels."""
    out: dict[str, dict] = {}
    for group in groups:
        for e in group:
            cur = out.get(e["zh"])
            if cur is None:
                out[e["zh"]] = {
                    "zh": e["zh"],
                    "meaning_en": e.get("meaning_en", ""),
                    "equivalents": {k: list(v) for k, v in (e.get("equivalents") or {}).items()},
                    "avoid": list(e.get("avoid") or []),
                    "register": e.get("register") or "neutral",
                    "category": e.get("category", ""),
                    "provenance": list(e.get("provenance") or []),
                    "license": e.get("license") or "unknown",
                    "confidence": e.get("confidence", "source"),
                }
                continue
            for lang, eqs in (e.get("equivalents") or {}).items():
                merged = cur["equivalents"].setdefault(lang, [])
                merged.extend(q for q in eqs if q not in merged)
            for a in e.get("avoid") or []:
                if a not in cur["avoid"]:
                    cur["avoid"].append(a)
            cur["meaning_en"] = cur["meaning_en"] or e.get("meaning_en", "")
            cur["category"] = cur["category"] or e.get("category", "")
            if cur["register"] == "neutral":
                cur["register"] = e.get("register") or "neutral"
            cur["provenance"].extend(
                p for p in (e.get("provenance") or []) if p not in cur["provenance"]
            )
            licenses = set(cur["license"].split(" AND ")) | {e.get("license") or "unknown"}
            cur["license"] = " AND ".join(sorted(licenses))
    return list(out.values())


def filter_entries(
    entries: list[dict], *, min_len: int = 2, tests_dir: str | Path | None = None
) -> list[dict]:
    """Keep categorized multi-character terms, optionally restricted to local subtitles."""
    kept = [e for e in entries if e.get("category") and len(e["zh"]) >= min_len]
    if tests_dir is None:
        return kept

    db = termdb.TermDB([termdb._entry(e) for e in kept])
    fired: set[str] = set()
    paths = sorted(Path(tests_dir).glob("*_zh.srt"))
    if not paths:
        raise ValueError(f"No *_zh.srt files in {tests_dir}")
    for p in paths:
        for cue in parse_srt(str(p)):
            fired.update(e.zh for e in db.match(cue.text))
    return [e for e in kept if e["zh"] in fired]


_ENRICH_PROMPT = (
    "You are compiling a translation glossary for Chinese historical drama "
    "(wuxia/xianxia/palace) subtitles.\n\n"
    "Expression: {zh}\n"
    "Known English renderings: {en}\n"
    "Known meaning: {meaning}\n\n"
    "Reply with exactly these lines, nothing else:\n"
    "meaning: <one-line figurative meaning in English>\n"
    "register: <historical|modern|internet_slang|neutral>\n"
    "category: <chengyu|title_honorific|wuxia_term|martial_arts|cultivation|culture_item|theatre|internet_slang>\n"
    "indonesian: <Indonesian rendering(s), semicolon-separated>\n"
    "avoid: <misleading literal rendering(s), semicolon-separated, or none>"
)


def _parse_kv(raw: str) -> dict[str, str]:
    """Read colon-separated enrichment fields."""
    out: dict[str, str] = {}
    for line in raw.splitlines():
        key, sep, val = line.partition(":")
        if sep and key.strip() and val.strip():
            out[key.strip().lower()] = val.strip()
    return out


def enrich(
    entries: list[dict],
    *,
    client=None,
    model: str = translate.DEFAULT_MODEL,
    complete_fn: Callable[..., str] = translate.complete,
) -> list[dict]:
    """Ask the server for missing fields without overwriting existing translations."""
    client = client or translate.make_client()
    for e in entries:
        needs_id = not e.get("equivalents", {}).get("id")
        if e.get("meaning_en") and e.get("category") and not needs_id:
            continue
        raw = complete_fn(
            client,
            _ENRICH_PROMPT.format(
                zh=e["zh"],
                en=" / ".join(e.get("equivalents", {}).get("en", [])) or "(none)",
                meaning=e.get("meaning_en") or "(unknown)",
            ),
            model,
        )
        kv = _parse_kv(raw or "")
        if not kv:
            continue
        before = deepcopy(e)
        if not e.get("meaning_en") and kv.get("meaning"):
            e["meaning_en"] = kv["meaning"]
        if not e.get("category") and kv.get("category"):
            e["category"] = kv["category"]
        if e.get("register", "neutral") == "neutral" and kv.get("register"):
            e["register"] = kv["register"]
        if needs_id and kv.get("indonesian"):
            e.setdefault("equivalents", {})["id"] = _split(kv["indonesian"])
        avoid = _split(kv.get("avoid", ""))
        if avoid and avoid[0].lower() != "none":
            e["avoid"] = list(dict.fromkeys(e.get("avoid", []) + avoid))
        if e != before:
            e["confidence"] = "llm"
            e.setdefault("provenance", []).append(f"model:{model}")
    return entries


def qc(entries: list[dict], *, langs: tuple[str, ...] = ("en", "id")) -> tuple[list[dict], dict]:
    """Keep usable translations and count entries by metadata field."""
    kept: list[dict] = []
    dropped = 0
    for e in entries:
        eqs = e.get("equivalents") or {}
        if len(e.get("zh", "")) < 2 or not any(eqs.get(lang) for lang in langs):
            dropped += 1
            continue
        kept.append(e)

    report: dict = {"kept": len(kept), "dropped": dropped}
    for axis in ("category", "license", "confidence"):
        counts: dict[str, int] = {}
        for e in kept:
            counts[e.get(axis) or "(unset)"] = counts.get(e.get(axis) or "(unset)", 0) + 1
        report[axis] = dict(sorted(counts.items(), key=lambda kv: -kv[1]))
    return kept, report


def noncommercial(entry: dict) -> bool:
    return bool(re.search(r"\bNC\b", entry.get("license", ""), re.IGNORECASE))


def emit(entries: list[dict], path: str | Path, *, exclude_nc: bool = False) -> int:
    """Write entries in sorted order for the runtime JSONL loader."""
    if exclude_nc:
        entries = [e for e in entries if not noncommercial(e)]
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.writelines(
            json.dumps(e, ensure_ascii=False) + "\n" for e in sorted(entries, key=lambda e: e["zh"])
        )
    return len(entries)
