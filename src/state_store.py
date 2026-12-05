from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any, Iterable

from src.models import PendingDeleteItem


def _ensure_parent(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


def load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    raw = path.read_text(encoding="utf-8").strip()
    if not raw:
        return default
    return json.loads(raw)


def save_json(path: Path, data: Any) -> None:
    _ensure_parent(path)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def load_checkpoint(path: Path) -> dict[str, int]:
    data = load_json(path, default={})
    normalized: dict[str, int] = {}
    if isinstance(data, dict):
        for folder, uid in data.items():
            try:
                normalized[str(folder)] = int(uid)
            except (TypeError, ValueError):
                continue
    return normalized


def save_checkpoint(path: Path, checkpoint: dict[str, int]) -> None:
    save_json(path, checkpoint)


def load_pending_delete(path: Path) -> list[PendingDeleteItem]:
    raw_items = load_json(path, default=[])
    items: list[PendingDeleteItem] = []
    for raw in raw_items:
        if not isinstance(raw, dict):
            continue
        try:
            items.append(
                PendingDeleteItem(
                    uid=str(raw["uid"]),
                    folder=str(raw["folder"]),
                    subject=str(raw.get("subject", "")),
                    message_id=str(raw.get("message_id", "")),
                    reason=str(raw.get("reason", "")),
                    created_at=str(raw.get("created_at", "")),
                    approved=bool(raw.get("approved", False)),
                )
            )
        except KeyError:
            continue
    return items


def save_pending_delete(path: Path, items: Iterable[PendingDeleteItem]) -> None:
    payload = [asdict(item) for item in items]
    save_json(path, payload)


def append_json_line(path: Path, record: dict[str, Any]) -> None:
    _ensure_parent(path)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")

