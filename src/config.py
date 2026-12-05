from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import keyring


def _as_bool(value: Optional[str], default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _as_int(value: Optional[str], default: int) -> int:
    if not value:
        return default
    return int(value)


def _as_float(value: Optional[str], default: float) -> float:
    if not value:
        return default
    return float(value)


def _get_password(env_name: str, username: str, fallback_key: str) -> str:
    direct = os.getenv(env_name)
    if direct:
        return direct

    keyring_service = os.getenv("KEYRING_SERVICE", "email-processing")
    if username:
        try:
            pw = keyring.get_password(keyring_service, username)
            if pw:
                return pw
            pw = keyring.get_password(keyring_service, fallback_key)
            if pw:
                return pw
        except Exception:
            return ""
    return ""


@dataclass(frozen=True)
class IMAPConfig:
    host: str
    port: int
    username: str
    password: str
    folder: str
    use_ssl: bool
    max_messages_per_run: int


@dataclass(frozen=True)
class SMTPConfig:
    host: str
    port: int
    username: str
    password: str
    sender: str
    use_tls: bool


@dataclass(frozen=True)
class OpenAIConfig:
    enabled: bool
    api_key: str
    model: str
    timeout_seconds: float
    temperature: float


@dataclass(frozen=True)
class RuntimeConfig:
    no_delete: bool
    pending_delete_folder: str
    rules_file: Path
    checkpoint_file: Path
    pending_delete_file: Path
    audit_log_file: Path
    delete_confirmation_token: str
    dry_run: bool


@dataclass(frozen=True)
class AppConfig:
    imap: IMAPConfig
    smtp: SMTPConfig
    openai: OpenAIConfig
    runtime: RuntimeConfig


def load_config(require_imap: bool = True) -> AppConfig:
    imap_user = os.getenv("IMAP_USERNAME", "").strip()
    smtp_user = os.getenv("SMTP_USERNAME", "").strip()

    imap_cfg = IMAPConfig(
        host=os.getenv("IMAP_HOST", "").strip(),
        port=_as_int(os.getenv("IMAP_PORT"), 993),
        username=imap_user,
        password=_get_password("IMAP_PASSWORD", imap_user, "imap_password"),
        folder=os.getenv("IMAP_FOLDER", "INBOX").strip() or "INBOX",
        use_ssl=_as_bool(os.getenv("IMAP_USE_SSL"), True),
        max_messages_per_run=_as_int(os.getenv("MAX_MESSAGES_PER_RUN"), 200),
    )

    smtp_cfg = SMTPConfig(
        host=os.getenv("SMTP_HOST", "").strip(),
        port=_as_int(os.getenv("SMTP_PORT"), 587),
        username=smtp_user,
        password=_get_password("SMTP_PASSWORD", smtp_user, "smtp_password"),
        sender=os.getenv("SMTP_FROM", "").strip(),
        use_tls=_as_bool(os.getenv("SMTP_USE_TLS"), True),
    )

    openai_api_key = os.getenv("OPENAI_API_KEY", "").strip()
    openai_cfg = OpenAIConfig(
        enabled=_as_bool(os.getenv("OPENAI_ENABLED"), False),
        api_key=openai_api_key,
        model=os.getenv("OPENAI_MODEL", "gpt-4.1-mini").strip() or "gpt-4.1-mini",
        timeout_seconds=_as_float(os.getenv("OPENAI_TIMEOUT_SECONDS"), 20.0),
        temperature=_as_float(os.getenv("OPENAI_TEMPERATURE"), 0.0),
    )

    runtime_cfg = RuntimeConfig(
        no_delete=_as_bool(os.getenv("NO_DELETE"), True),
        pending_delete_folder=os.getenv("PENDING_DELETE_FOLDER", "Pending Delete").strip()
        or "Pending Delete",
        rules_file=Path(os.getenv("RULES_FILE", "config/rules.yml")),
        checkpoint_file=Path(os.getenv("CHECKPOINT_FILE", "state/checkpoint.json")),
        pending_delete_file=Path(os.getenv("PENDING_DELETE_FILE", "state/pending_delete.json")),
        audit_log_file=Path(os.getenv("AUDIT_LOG_FILE", "logs/processor.log")),
        delete_confirmation_token=os.getenv("DELETE_CONFIRMATION_TOKEN", "DELETE_APPROVED").strip()
        or "DELETE_APPROVED",
        dry_run=_as_bool(os.getenv("DRY_RUN"), False),
    )

    if require_imap and (not imap_cfg.host or not imap_cfg.username or not imap_cfg.password):
        raise ValueError("IMAP-Konfiguration unvollstaendig: IMAP_HOST, IMAP_USERNAME, IMAP_PASSWORD.")

    return AppConfig(imap=imap_cfg, smtp=smtp_cfg, openai=openai_cfg, runtime=runtime_cfg)
