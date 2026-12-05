from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.actions.delete_guard import DeleteGuard
from src.models import ParsedEmail


def _mail(uid: str = "1") -> ParsedEmail:
    return ParsedEmail(
        uid=uid,
        folder="INBOX",
        message_id=f"<{uid}@example.com>",
        subject="Subject",
        sender="sender@example.com",
        recipients=[],
        cc=[],
        date=None,
        text_body="",
        html_body="",
        flags=[],
        attachments=[],
    )


class DeleteGuardTests(unittest.TestCase):
    def test_queue_approve_remove(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            pending_file = Path(tmp) / "pending_delete.json"
            guard = DeleteGuard(pending_file)

            queued = guard.queue(_mail("10"), "test")
            self.assertEqual(queued.uid, "10")
            self.assertEqual(len(guard.list_items()), 1)

            approved = guard.approve_uids({"10"})
            self.assertEqual(len(approved), 1)
            self.assertTrue(approved[0].approved)

            guard.remove_uids({"10"})
            self.assertEqual(len(guard.list_items()), 0)


if __name__ == "__main__":
    unittest.main()

