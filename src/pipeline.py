from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Iterable

from src.actions.delete_guard import DeleteGuard
from src.actions.safe_actions import SafeActions
from src.classifier import decide, load_rules
from src.config import AppConfig
from src.imap_client import ImapClient
from src.models import ParsedEmail
from src.parser import parse_message
from src.state_store import append_json_line, load_checkpoint, save_checkpoint

logger = logging.getLogger(__name__)


def _uid_to_int(uid: str) -> int:
    try:
        return int(uid)
    except (TypeError, ValueError):
        return 0


def _audit_payload(
    mail: ParsedEmail,
    decision_action: str,
    success: bool,
    reason: str,
    error: str | None = None,
) -> dict[str, object]:
    return {
        "timestamp": datetime.now(tz=timezone.utc).isoformat(),
        "uid": mail.uid,
        "folder": mail.folder,
        "message_id": mail.message_id,
        "subject": mail.subject,
        "action": decision_action,
        "success": success,
        "reason": reason,
        "error": error or "",
    }


def process_inbox(config: AppConfig) -> dict[str, int]:
    checkpoint = load_checkpoint(config.runtime.checkpoint_file)
    last_uid = checkpoint.get(config.imap.folder, 0)
    rules = load_rules(config.runtime.rules_file)
    delete_guard = DeleteGuard(config.runtime.pending_delete_file)

    processed = 0
    failed = 0
    newest_uid = last_uid

    with ImapClient(config.imap) as imap_client:
        safe_actions = SafeActions(
            imap_client=imap_client,
            delete_guard=delete_guard,
            pending_delete_folder=config.runtime.pending_delete_folder,
            dry_run=config.runtime.dry_run,
        )
        messages = imap_client.fetch_new_messages(
            folder=config.imap.folder,
            last_uid=last_uid,
            limit=config.imap.max_messages_per_run,
        )
        logger.info("Neue Nachrichten gefunden: %s", len(messages))

        for raw_message in messages:
            mail = parse_message(raw_message, config.imap.folder)
            decision_reason = ""
            try:
                decision = decide(mail, rules=rules, openai_cfg=config.openai)
                decision_reason = decision.reason
                safe_actions.apply(mail, decision)
                processed += 1
                append_json_line(
                    config.runtime.audit_log_file,
                    _audit_payload(mail, decision.action, True, decision.reason),
                )
            except Exception as exc:  # pragma: no cover - defensive path
                failed += 1
                logger.exception("Fehler bei Nachricht UID=%s: %s", mail.uid, exc)
                append_json_line(
                    config.runtime.audit_log_file,
                    _audit_payload(mail, "error", False, decision_reason, error=str(exc)),
                )

            newest_uid = max(newest_uid, _uid_to_int(mail.uid))

    checkpoint[config.imap.folder] = newest_uid
    save_checkpoint(config.runtime.checkpoint_file, checkpoint)

    summary = {"processed": processed, "failed": failed, "last_uid": newest_uid}
    logger.info("Pipeline-Ergebnis: %s", summary)
    return summary


def confirm_delete(config: AppConfig, uids: Iterable[str], confirmation_token: str) -> dict[str, int]:
    if confirmation_token != config.runtime.delete_confirmation_token:
        raise ValueError("Loeschbestaetigung ungueltig.")
    if config.runtime.no_delete:
        raise ValueError("NO_DELETE=true aktiv. Finales Loeschen ist deaktiviert.")

    uid_set = {uid.strip() for uid in uids if uid and uid.strip()}
    if not uid_set:
        raise ValueError("Es wurden keine UIDs fuer die Loeschung uebergeben.")

    delete_guard = DeleteGuard(config.runtime.pending_delete_file)
    approved = delete_guard.approve_uids(uid_set)
    if not approved:
        return {"deleted": 0, "not_found": len(uid_set)}

    deleted = 0
    with ImapClient(config.imap) as imap_client:
        for item in approved:
            imap_client.select_folder(item.folder)
            imap_client.delete(item.uid)
            deleted += 1
            append_json_line(
                config.runtime.audit_log_file,
                {
                    "timestamp": datetime.now(tz=timezone.utc).isoformat(),
                    "uid": item.uid,
                    "folder": item.folder,
                    "message_id": item.message_id,
                    "subject": item.subject,
                    "action": "delete_confirmed",
                    "success": True,
                    "reason": item.reason,
                    "error": "",
                },
            )

    delete_guard.remove_uids({item.uid for item in approved})
    return {"deleted": deleted, "not_found": len(uid_set) - deleted}
