"""Read optional episode metadata."""

from __future__ import annotations

import json
import re
from pathlib import Path


def _meta_path(srt_path: str | Path) -> Path:
    p = Path(srt_path)
    vid = p.stem.removesuffix("_zh")
    return p.with_name(f"{vid}_metadata.json")


def load_metadata(srt_path: str | Path) -> dict | None:
    """The metadata object paired with an .srt, or None if there's no file."""
    mp = _meta_path(srt_path)
    if not mp.exists():
        return None
    data = json.loads(mp.read_text(encoding="utf-8-sig"))
    if isinstance(data, list):
        return data[0] if data else None
    return data or None


def synopsis_for_srt(srt_path: str | Path) -> str | None:
    """Context block (title + episode + desc) from metadata, or None if absent."""
    meta = load_metadata(srt_path)
    if not meta:
        return None
    title = (meta.get("album_title") or "").strip()
    desc = (meta.get("album_desc") or "").strip()
    ep = re.search(r"_(\d+)$", meta.get("video_title") or "")
    if title and ep:
        head = f"剧名：{title}（第{ep.group(1)}集）"
    elif title:
        head = f"剧名：{title}"
    else:
        head = ""
    parts = [x for x in (head, f"简介：{desc}" if desc else "") if x]
    return "\n".join(parts) or None
