from __future__ import annotations

from datetime import datetime
from typing import Any

from src.models import EmailAttachment, ParsedEmail


def _collect_attachments(msg: Any) -> list[EmailAttachment]:
    collected: list[EmailAttachment] = []
    for attachment in getattr(msg, "attachments", []) or []:
        payload = getattr(attachment, "payload", b"")
        size = len(payload) if payload is not None else 0
        collected.append(
            EmailAttachment(
                filename=str(getattr(attachment, "filename", "") or ""),
                content_type=str(getattr(attachment, "content_type", "") or ""),
                size_bytes=size,
            )
        )
    return collected


def _normalize_date(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        return value
    return None


def parse_message(msg: Any, folder: str) -> ParsedEmail:
    recipients = list(getattr(msg, "to", []) or [])
    cc = list(getattr(msg, "cc", []) or [])
    flags = [str(flag) for flag in (getattr(msg, "flags", ()) or ())]

    return ParsedEmail(
        uid=str(getattr(msg, "uid", "")),
        folder=folder,
        message_id=str(getattr(msg, "message_id", "") or ""),
        subject=str(getattr(msg, "subject", "") or ""),
        sender=str(getattr(msg, "from_", "") or ""),
        recipients=recipients,
        cc=cc,
        date=_normalize_date(getattr(msg, "date", None)),
        text_body=str(getattr(msg, "text", "") or ""),
        html_body=str(getattr(msg, "html", "") or ""),
        flags=flags,
        attachments=_collect_attachments(msg),
    )

