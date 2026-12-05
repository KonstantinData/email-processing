from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import yaml
from openai import OpenAI

from src.config import OpenAIConfig
from src.models import ParsedEmail, RuleDecision

logger = logging.getLogger(__name__)


def load_rules(rules_file: Path) -> dict[str, Any]:
    if not rules_file.exists():
        return {"defaults": {}, "rules": []}
    raw = rules_file.read_text(encoding="utf-8")
    data = yaml.safe_load(raw) or {}
    if not isinstance(data, dict):
        return {"defaults": {}, "rules": []}
    data.setdefault("defaults", {})
    data.setdefault("rules", [])
    return data


def _contains_any(text: str, needles: list[str]) -> bool:
    lowered = text.lower()
    return any(needle.lower() in lowered for needle in needles if needle)


def _has_extension(mail: ParsedEmail, extensions: list[str]) -> bool:
    wanted = {ext.lower().lstrip(".") for ext in extensions}
    for attachment in mail.attachments:
        if "." not in attachment.filename:
            continue
        extension = attachment.filename.rsplit(".", 1)[1].lower()
        if extension in wanted:
            return True
    return False


def _matches_rule(mail: ParsedEmail, conditions: dict[str, Any]) -> bool:
    subject_contains = conditions.get("subject_contains", [])
    if subject_contains and not _contains_any(mail.subject, subject_contains):
        return False

    sender_contains = conditions.get("sender_contains", [])
    if sender_contains and not _contains_any(mail.sender, sender_contains):
        return False

    body_contains = conditions.get("body_contains", [])
    body_text = f"{mail.text_body}\n{mail.html_body}"
    if body_contains and not _contains_any(body_text, body_contains):
        return False

    has_attachments = conditions.get("has_attachments")
    if has_attachments is not None:
        if bool(has_attachments) != bool(mail.attachments):
            return False

    attachment_extension_in = conditions.get("attachment_extension_in", [])
    if attachment_extension_in and not _has_extension(mail, attachment_extension_in):
        return False

    return True


def _decision_from_rule(payload: dict[str, Any], fallback_reason: str) -> RuleDecision:
    return RuleDecision(
        action=str(payload.get("action", "keep")),
        reason=str(payload.get("reason", fallback_reason)),
        target_folder=payload.get("target_folder"),
        mark_seen=bool(payload.get("mark_seen", False)),
        mark_flagged=bool(payload.get("mark_flagged", False)),
        labels=[str(label) for label in payload.get("labels", [])],
        delete_candidate=bool(payload.get("delete_candidate", False)),
        metadata={"rule_name": payload.get("name", "")},
    )


def _default_decision(defaults: dict[str, Any]) -> RuleDecision:
    if not defaults:
        return RuleDecision()
    return _decision_from_rule(defaults, "Standardentscheidung aus Defaults.")


def _extract_json(text: str) -> dict[str, Any]:
    text = text.strip()
    if text.startswith("{") and text.endswith("}"):
        return json.loads(text)

    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        return json.loads(text[start : end + 1])

    raise ValueError("Kein JSON-Objekt gefunden.")


def _openai_fallback(mail: ParsedEmail, config: OpenAIConfig) -> RuleDecision | None:
    if not config.enabled or not config.api_key:
        return None

    client = OpenAI(api_key=config.api_key, timeout=config.timeout_seconds)
    prompt = (
        "Bewerte diese E-Mail fuer eine sichere Vor-Klassifikation. "
        "Antwort NUR als JSON mit den Feldern action, reason, mark_seen, mark_flagged, delete_candidate. "
        "Erlaubte action-Werte: keep, flag, queue_delete.\n\n"
        f"Betreff: {mail.subject}\n"
        f"Absender: {mail.sender}\n"
        f"Text: {(mail.text_body or mail.html_body)[:2000]}"
    )

    response = client.responses.create(
        model=config.model,
        input=prompt,
        temperature=config.temperature,
    )
    payload = _extract_json(response.output_text or "{}")

    action = str(payload.get("action", "keep")).strip().lower()
    if action not in {"keep", "flag", "queue_delete"}:
        action = "keep"

    return RuleDecision(
        action=action,
        reason=str(payload.get("reason", "OpenAI-Fallback ohne Begruendung.")),
        mark_seen=bool(payload.get("mark_seen", False)),
        mark_flagged=bool(payload.get("mark_flagged", action == "flag")),
        delete_candidate=bool(payload.get("delete_candidate", action == "queue_delete")),
        metadata={"rule_name": "openai_fallback"},
    )


def decide(mail: ParsedEmail, rules: dict[str, Any], openai_cfg: OpenAIConfig) -> RuleDecision:
    defaults = rules.get("defaults", {})
    all_rules = rules.get("rules", [])

    for entry in all_rules:
        if not isinstance(entry, dict):
            continue
        conditions = entry.get("when", {})
        if not isinstance(conditions, dict):
            continue
        if _matches_rule(mail, conditions):
            outcome = entry.get("then", {})
            if not isinstance(outcome, dict):
                outcome = {}
            combined = {"name": entry.get("name", ""), **defaults, **outcome}
            return _decision_from_rule(combined, "Regel getroffen.")

    try:
        fallback = _openai_fallback(mail, openai_cfg)
        if fallback:
            return fallback
    except Exception as exc:  # pragma: no cover - defensive path
        logger.warning("OpenAI-Fallback fehlgeschlagen: %s", exc)

    return _default_decision(defaults)

