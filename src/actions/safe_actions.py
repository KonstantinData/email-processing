from __future__ import annotations

import logging

from src.actions.delete_guard import DeleteGuard
from src.imap_client import ImapClient
from src.models import ParsedEmail, RuleDecision

logger = logging.getLogger(__name__)


class SafeActions:
    """Apply safe actions only. No hard delete is executed here."""

    def __init__(
        self,
        imap_client: ImapClient,
        delete_guard: DeleteGuard,
        pending_delete_folder: str,
        dry_run: bool = False,
    ) -> None:
        self.imap = imap_client
        self.delete_guard = delete_guard
        self.pending_delete_folder = pending_delete_folder
        self.dry_run = dry_run

    def apply(self, mail: ParsedEmail, decision: RuleDecision) -> None:
        if self.dry_run:
            logger.info("[DRY_RUN] %s => %s", mail.uid, decision.action)
            return

        if decision.mark_seen:
            self.imap.mark_seen(mail.uid)
        if decision.mark_flagged or decision.action == "flag":
            self.imap.mark_flagged(mail.uid)

        if decision.action == "move" and decision.target_folder:
            self.imap.move(mail.uid, decision.target_folder)

        if decision.action == "queue_delete" or decision.delete_candidate:
            self.delete_guard.queue(mail, decision.reason)
            if self.pending_delete_folder:
                self.imap.move(mail.uid, self.pending_delete_folder)

