from __future__ import annotations

import argparse
import json
import logging
import sys
from dataclasses import replace

from src.actions.delete_guard import DeleteGuard
from src.config import load_config
from src.logging_setup import setup_logging
from src.pipeline import confirm_delete, process_inbox


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="E-Mail Processing Pipeline")
    sub = parser.add_subparsers(dest="command", required=True)

    process_cmd = sub.add_parser("process", help="Regulaere E-Mail-Verarbeitung ohne Hard-Delete")
    process_cmd.add_argument("--dry-run", action="store_true", help="Keine IMAP-Aktionen ausfuehren")

    delete_cmd = sub.add_parser(
        "confirm-delete",
        help="Finale Loeschung aus der Pending-Queue (nur mit Bestaetigungstoken)",
    )
    delete_cmd.add_argument("--uids", required=True, help="Kommagetrennte UID-Liste")
    delete_cmd.add_argument("--token", required=True, help="Bestaetigungstoken")

    sub.add_parser("list-pending", help="Zeigt alle Pending-Delete-Eintraege")
    return parser


def main(argv: list[str] | None = None) -> int:
    setup_logging()
    logger = logging.getLogger(__name__)
    args = _build_parser().parse_args(argv)

    require_imap = args.command in {"process", "confirm-delete"}
    try:
        config = load_config(require_imap=require_imap)
    except Exception as exc:
        logger.error("Konfigurationsfehler: %s", exc)
        return 2

    if args.command == "process":
        if args.dry_run:
            config = replace(config, runtime=replace(config.runtime, dry_run=True))
        result = process_inbox(config)
        print(json.dumps(result, ensure_ascii=False))
        return 0 if result.get("failed", 0) == 0 else 1

    if args.command == "confirm-delete":
        uids = [entry.strip() for entry in args.uids.split(",") if entry.strip()]
        result = confirm_delete(config, uids=uids, confirmation_token=args.token)
        print(json.dumps(result, ensure_ascii=False))
        return 0

    if args.command == "list-pending":
        guard = DeleteGuard(config.runtime.pending_delete_file)
        payload = [item.__dict__ for item in guard.list_items()]
        print(json.dumps(payload, ensure_ascii=False))
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
