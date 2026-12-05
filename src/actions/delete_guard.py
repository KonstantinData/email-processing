from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

from src.models import ParsedEmail, PendingDeleteItem
from src.state_store import load_pending_delete, save_pending_delete


class DeleteGuard:
    def __init__(self, pending_file: Path) -> None:
        self.pending_file = pending_file

    def list_items(self) -> list[PendingDeleteItem]:
        return load_pending_delete(self.pending_file)

    def queue(self, mail: ParsedEmail, reason: str) -> PendingDeleteItem:
        items = self.list_items()
        for existing in items:
            if existing.uid == mail.uid and existing.folder == mail.folder:
                return existing

        new_item = PendingDeleteItem(
            uid=mail.uid,
            folder=mail.folder,
            subject=mail.subject,
            message_id=mail.message_id,
            reason=reason,
            created_at=datetime.now(tz=timezone.utc).isoformat(),
            approved=False,
        )
        items.append(new_item)
        save_pending_delete(self.pending_file, items)
        return new_item

    def approve_uids(self, uids: set[str]) -> list[PendingDeleteItem]:
        updated: list[PendingDeleteItem] = []
        approved: list[PendingDeleteItem] = []
        for item in self.list_items():
            if item.uid in uids:
                changed = replace(item, approved=True)
                updated.append(changed)
                approved.append(changed)
            else:
                updated.append(item)
        save_pending_delete(self.pending_file, updated)
        return approved

    def approved_items(self) -> list[PendingDeleteItem]:
        return [item for item in self.list_items() if item.approved]

    def remove_uids(self, uids: set[str]) -> None:
        remaining = [item for item in self.list_items() if item.uid not in uids]
        save_pending_delete(self.pending_file, remaining)

