from __future__ import annotations

import logging
import time
from typing import Any

from imap_tools import MailBox
try:
    from imap_tools import MailBoxUnencrypted
except ImportError:  # pragma: no cover - optional API surface
    MailBoxUnencrypted = None  # type: ignore[assignment]

from src.config import IMAPConfig

logger = logging.getLogger(__name__)


class ImapClient:
    def __init__(self, config: IMAPConfig, retries: int = 3, retry_delay_seconds: float = 1.0) -> None:
        self.config = config
        self.retries = retries
        self.retry_delay_seconds = retry_delay_seconds
        self._mailbox: MailBox | None = None

    def connect(self) -> None:
        mailbox_cls = MailBox
        if not self.config.use_ssl and MailBoxUnencrypted is not None:
            mailbox_cls = MailBoxUnencrypted
        self._mailbox = mailbox_cls(self.config.host, self.config.port)
        self._mailbox.login(
            self.config.username,
            self.config.password,
            initial_folder=self.config.folder,
        )
        logger.info("IMAP verbunden: %s (%s)", self.config.host, self.config.folder)

    def close(self) -> None:
        if self._mailbox is None:
            return
        try:
            self._mailbox.logout()
        finally:
            self._mailbox = None

    def __enter__(self) -> "ImapClient":
        self.connect()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:  # type: ignore[override]
        self.close()

    @property
    def mailbox(self) -> MailBox:
        if self._mailbox is None:
            raise RuntimeError("IMAP-Verbindung ist nicht aufgebaut.")
        return self._mailbox

    def _run(self, fn, *args, **kwargs):
        last_error: Exception | None = None
        for attempt in range(1, self.retries + 1):
            try:
                return fn(*args, **kwargs)
            except Exception as exc:  # pragma: no cover - defensive path
                last_error = exc
                logger.warning("IMAP-Operation fehlgeschlagen (Versuch %s/%s): %s", attempt, self.retries, exc)
                if attempt < self.retries:
                    time.sleep(self.retry_delay_seconds)
        if last_error is not None:
            raise last_error
        raise RuntimeError("Unerwarteter Fehler in IMAP-Retry-Loop.")

    def select_folder(self, folder: str) -> None:
        self._run(self.mailbox.folder.set, folder)

    def ensure_folder(self, folder: str) -> None:
        if not folder:
            return
        exists = self._run(self.mailbox.folder.exists, folder)
        if not exists:
            self._run(self.mailbox.folder.create, folder)
            logger.info("IMAP-Ordner angelegt: %s", folder)

    def fetch_new_messages(self, folder: str, last_uid: int, limit: int) -> list[Any]:
        self.select_folder(folder)
        criteria = f"UID {max(last_uid + 1, 1)}:*"
        messages = list(
            self._run(
                self.mailbox.fetch,
                criteria,
                reverse=False,
                bulk=50,
                limit=limit,
                mark_seen=False,
            )
        )
        return messages

    def mark_seen(self, uid: str) -> None:
        self._run(self.mailbox.flag, [uid], ["\\Seen"], True)

    def mark_flagged(self, uid: str) -> None:
        self._run(self.mailbox.flag, [uid], ["\\Flagged"], True)

    def move(self, uid: str, target_folder: str) -> None:
        self.ensure_folder(target_folder)
        self._run(self.mailbox.move, [uid], target_folder)

    def delete(self, uid: str) -> None:
        self._run(self.mailbox.delete, [uid])
