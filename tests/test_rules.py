from __future__ import annotations

import unittest

from src.classifier import decide
from src.config import OpenAIConfig
from src.models import ParsedEmail


def _mail(subject: str, sender: str, body: str) -> ParsedEmail:
    return ParsedEmail(
        uid="100",
        folder="INBOX",
        message_id="<id@example.com>",
        subject=subject,
        sender=sender,
        recipients=[],
        cc=[],
        date=None,
        text_body=body,
        html_body="",
        flags=[],
        attachments=[],
    )


class RuleEngineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.rules = {
            "defaults": {"action": "keep", "reason": "default"},
            "rules": [
                {
                    "name": "Invoice",
                    "when": {"subject_contains": ["invoice"]},
                    "then": {"action": "move", "target_folder": "INBOX/Finance", "reason": "invoice matched"},
                },
                {
                    "name": "Spam",
                    "when": {"body_contains": ["lottery"]},
                    "then": {"action": "queue_delete", "delete_candidate": True, "reason": "spam matched"},
                },
            ],
        }
        self.openai_disabled = OpenAIConfig(
            enabled=False,
            api_key="",
            model="gpt-4.1-mini",
            timeout_seconds=10.0,
            temperature=0.0,
        )

    def test_subject_rule_wins(self) -> None:
        mail = _mail("Your INVOICE is ready", "billing@example.com", "hello")
        decision = decide(mail, self.rules, self.openai_disabled)
        self.assertEqual(decision.action, "move")
        self.assertEqual(decision.target_folder, "INBOX/Finance")

    def test_default_rule_is_used(self) -> None:
        mail = _mail("Hello", "foo@example.com", "normal text")
        decision = decide(mail, self.rules, self.openai_disabled)
        self.assertEqual(decision.action, "keep")

    def test_spam_rule_queue_delete(self) -> None:
        mail = _mail("FYI", "x@example.com", "lottery winner")
        decision = decide(mail, self.rules, self.openai_disabled)
        self.assertEqual(decision.action, "queue_delete")
        self.assertTrue(decision.delete_candidate)


if __name__ == "__main__":
    unittest.main()

