from __future__ import annotations

import unittest
from datetime import datetime, timezone

from src.parser import parse_message


class _Attachment:
    def __init__(self, filename: str, content_type: str, payload: bytes) -> None:
        self.filename = filename
        self.content_type = content_type
        self.payload = payload


class _Mail:
    uid = "42"
    message_id = "<abc@example.com>"
    subject = "Test"
    from_ = "sender@example.com"
    to = ["to@example.com"]
    cc = ["cc@example.com"]
    date = datetime.now(timezone.utc)
    text = "plain text"
    html = "<p>plain text</p>"
    flags = ("\\Seen",)
    attachments = [_Attachment("file.pdf", "application/pdf", b"1234")]


class ParserTests(unittest.TestCase):
    def test_parse_message_maps_core_fields(self) -> None:
        parsed = parse_message(_Mail(), folder="INBOX")
        self.assertEqual(parsed.uid, "42")
        self.assertEqual(parsed.folder, "INBOX")
        self.assertEqual(parsed.subject, "Test")
        self.assertEqual(parsed.sender, "sender@example.com")
        self.assertEqual(len(parsed.attachments), 1)
        self.assertEqual(parsed.attachments[0].size_bytes, 4)


if __name__ == "__main__":
    unittest.main()

