from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional


@dataclass(slots=True)
class EmailAttachment:
    filename: str
    content_type: str
    size_bytes: int


@dataclass(slots=True)
class ParsedEmail:
    uid: str
    folder: str
    message_id: str
    subject: str
    sender: str
    recipients: list[str]
    cc: list[str]
    date: Optional[datetime]
    text_body: str
    html_body: str
    flags: list[str]
    attachments: list[EmailAttachment] = field(default_factory=list)

    @property
    def searchable_text(self) -> str:
        parts = [self.subject, self.sender, self.text_body, self.html_body]
        return "\n".join(part for part in parts if part).lower()


@dataclass(slots=True)
class RuleDecision:
    action: str = "keep"
    reason: str = "Keine Regel hat gegriffen."
    target_folder: Optional[str] = None
    mark_seen: bool = False
    mark_flagged: bool = False
    labels: list[str] = field(default_factory=list)
    delete_candidate: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class PendingDeleteItem:
    uid: str
    folder: str
    subject: str
    message_id: str
    reason: str
    created_at: str
    approved: bool = False


@dataclass(slots=True)
class ProcessResult:
    uid: str
    decision: RuleDecision
    success: bool
    error: Optional[str] = None

