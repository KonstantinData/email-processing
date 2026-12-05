# email-processing

Automatisierte E-Mail-Verarbeitung mit IMAP, regelbasierter Klassifizierung und gesichertem Zwei-Phasen-Loeschprozess.

## Ziele

- E-Mails robust per UID verarbeiten (idempotent).
- Entscheidungen regelbasiert treffen (optional OpenAI-Fallback).
- Keine finale Loeschung ohne explizite Bestaetigung.

## Projektstruktur

```text
src/
  actions/
    delete_guard.py
    safe_actions.py
  classifier.py
  config.py
  imap_client.py
  logging_setup.py
  main.py
  parser.py
  pipeline.py
  smtp_client.py
  state_store.py
config/
  rules.yml
state/
  .gitkeep
logs/
  .gitkeep
tests/
  test_delete_guard.py
  test_parser.py
  test_rules.py
.github/workflows/
  process-mails.yml
  confirm-delete.yml
```

## Installation

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## Erforderliche Umgebungsvariablen

Mindestens notwendig fuer den Verarbeitungsrun:

- `IMAP_HOST`
- `IMAP_PORT` (Default: `993`)
- `IMAP_USERNAME`
- `IMAP_PASSWORD` (oder alternativ im `keyring`)

Optional:

- `IMAP_FOLDER` (Default: `INBOX`)
- `IMAP_USE_SSL` (Default: `true`)
- `MAX_MESSAGES_PER_RUN` (Default: `200`)
- `OPENAI_ENABLED` (`true`/`false`, Default: `false`)
- `OPENAI_API_KEY`
- `OPENAI_MODEL` (Default: `gpt-4.1-mini`)
- `NO_DELETE` (Default: `true`)
- `DRY_RUN` (Default: `false`)
- `DELETE_CONFIRMATION_TOKEN` (Default: `DELETE_APPROVED`)

## Regeln

Standardregeln liegen in `config/rules.yml`. Jede Regel besteht aus:

- `when`: Bedingungen (`subject_contains`, `sender_contains`, `body_contains`, `has_attachments`, `attachment_extension_in`)
- `then`: Ergebnis (`action`, `target_folder`, `mark_seen`, `mark_flagged`, `delete_candidate`, `reason`)

Erlaubte Aktionen:

- `keep`
- `flag`
- `move`
- `queue_delete`

## Ausfuehrung

Normale Verarbeitung:

```bash
python -m src.main process
```

Simulation (keine IMAP-Aktionen):

```bash
python -m src.main process --dry-run
```

Pending-Delete-Liste anzeigen:

```bash
python -m src.main list-pending
```

Finale Loeschung (nur mit Freigabe):

```bash
python -m src.main confirm-delete --uids "123,124" --token "DELETE_APPROVED"
```

## Sicherheitsprinzipien

1. Standardmaessig ist `NO_DELETE=true`.
2. Loeschkandidaten werden nur vorgemerkt (`state/pending_delete.json`) und optional in den Pending-Ordner verschoben.
3. Finale Loeschung braucht einen separaten Freigabeschritt mit Token.

## GitHub Actions

- `process-mails.yml` startet nur manuell. Der automatische Zeitplan ist vorerst deaktiviert.
- `confirm-delete.yml`: manuelle, bestaetigte Loeschung per `workflow_dispatch`.

## Tests

```bash
python -m unittest discover -s tests -p "test_*.py"
```
