# wiso-steuer-web-mcp

Cross-platform **MCP server, CLI & reusable agent skill** over **WISO Steuer Web** (`steuer-web.de`)'s REST API for structured receipt preparation and draft tax return entry.

> **Haftungsausschluss / Disclaimer:** Dieses Projekt ist ein **inoffizielles, unabhängiges Open-Source-Werkzeug** und wird **weder von der Buhl Data Service GmbH noch von WISO Steuer unterstützt, gesponsert oder autorisiert** (*not affiliated with, endorsed by, or supported by Buhl Data Service GmbH / WISO Steuer*). Es nutzt undokumentierte Web-Endpunkte von `steuer-web.de`, die sich jederzeit ändern können und ggf. Nutzungsbedingungen unterliegen — Nutzung auf eigene Gefahr. Dieses Projekt leistet **keine Steuerberatung** im Sinne des StBerG. Alle Eingaben müssen vom Nutzer fachlich geprüft und manuell über `steuer-web.de` eingereicht werden; verbindliche ELSTER-/ABA- und Formularabgabe-Endpunkte sind technisch nicht implementiert.

> **Web vs. macOS Desktop:** Für eine lokale macOS-Desktop-Integration über die Apple Accessibility API (`SteuerMac`) siehe das verwandte Projekt [`tsgoff/wiso-steuer-mcp`](https://github.com/tsgoff/wiso-steuer-mcp). Dieses Repository steuert stattdessen die plattformübergreifende Web-App **WISO Steuer Web** (`steuer-web.de`) über deren REST-API an.

---

## Architektur (Draft-Only Safety)

```text
┌────────────────────────────────────────────────────────────────────┐
│  Schicht 1: Agent-Skill (skill/wiso-steuer-assistant)              │
│  PDFs / CSVs / Belege → Staging-JSON + Prüfreport (Human Review!)  │
└───────────────────────────────┬────────────────────────────────────┘
                                │ erst nach Nutzer-Freigabe
                                ▼
┌────────────────────────────────────────────────────────────────────┐
│  Schicht 2: MCP-Server & CLI (src/wiso_steuer_mcp/)                │
│  • dry_run=True als Default (Diff-Vorschau vor jedem Schreibvorgang)│
│  • Overwrite-/VaSt-Schutz (allow_overwrite=False als Default)      │
│  • Verbotene Endpunkte: null ELSTER-/ABA-/Formular-Abgabe-Tools    │
└───────────────────────────────┬────────────────────────────────────┘
                                │ httpx REST + Hybrid Playwright SSO
                                ▼
┌────────────────────────────────────────────────────────────────────┐
│  WISO Steuer Web (steuer-web.de/cluster/<cluster>/rest/...)        │
│  • Sichtbares Chromium-Login für Buhl-SSO + 2FA                    │
│  • Runtime-Discovery der Web-Client-Konfiguration aus JS-Bundles   │
└────────────────────────────────────────────────────────────────────┘
```

---

## Voraussetzungen & Installation

- **Python ≥ 3.12**
- **uv** ([astral.sh/uv](https://docs.astral.sh/uv/))
- Ein **Buhl-Konto / WISO Steuer Web**-Zugang (für das kostenlose anonyme `Musterfall`-Testing ist kein Login erforderlich)

```bash
git clone https://github.com/patrickwerz/wiso-steuer-web-mcp.git
cd wiso-steuer-web-mcp

# Abhängigkeiten (inkl. Playwright für Buhl-SSO-Login & Pytest) installieren
uv sync --extra auth --extra dev

# Chromium für den interaktiven SSO/2FA-Login installieren
uv run playwright install chromium

# Unit-Tests ausführen
uv run pytest
```

---

## Authentifizierung & Runtime-Konfiguration

1. Starte `uv run wiso-steuer login` (oder lasse einen MCP-Agenten `initiate_login` aufrufen).
2. Es öffnet sich ein sichtbares Chromium-Fenster unter `https://www.steuer-web.de/verwaltung`. Melde dich dort regulär mit deinem Buhl-Konto (inkl. 2FA) an.
3. Nach erfolgreichem Login werden `restState` (`buhlTicket`, `userGlobalId`, `sessionId`) und Cookies lokal mit Dateiberechtigung `0600` unter `~/.config/wiso-steuer-mcp/state.json` gespeichert (konfigurierbar via `WISO_SESSION_DIR`; falls im Repo-Root ein `.session/`-Ordner existiert, wird dieser genutzt und per `.gitignore` ausgeschlossen).

**Keine fest einprogrammierten Client-Secrets:** Dieses Repository enthält keine hartcodierten Buhl-`appSecret`-Strings. `WisoClient` liest die jeweiligen Client-Konfigurationen zur Laufzeit direkt aus den öffentlichen Frontend-Bundles von `steuer-web.de` aus und cached sie im lokalen Session-State. Optional können sie über Umgebungsvariablen überschrieben werden:

- `WISO_MANAGEMENT_APP_SECRET`
- `WISO_EDITOR_APP_SECRET`
- `WISO_SESSION_DIR` (alternativer Ordner für Session-State und Browser-Profil)

---

## MCP-Server & Skill einbinden

### MCP-Server registrieren (Antigravity / Claude Desktop / Cursor)

```json
{
  "mcpServers": {
    "wiso-steuer": {
      "command": "uv",
      "args": [
        "run",
        "--directory",
        "/ABSOLUTER/PFAD/ZU/wiso-steuer-web-mcp",
        "wiso-steuer-mcp"
      ]
    }
  }
}
```

### Wiederverwendbaren Skill installieren

Den Ordner [`skill/wiso-steuer-assistant`](skill/wiso-steuer-assistant) in dein Skill-Verzeichnis kopieren oder symlinken:

```bash
# Beispiel global für kompatible Agents
mkdir -p ~/.agents/skills
ln -s "$(pwd)/skill/wiso-steuer-assistant" ~/.agents/skills/wiso-steuer-assistant
```

---

## CLI-Beispiele

```bash
# Sichere Exploration gegen einen anonymen Musterfall (ohne Login)
uv run wiso-steuer sample start --sample-type SINGLE
uv run wiso-steuer nav
uv run wiso-steuer nav --dialog-path AA
uv run wiso-steuer dialog 'AA[M]\AA0001'
uv run wiso-steuer tax-value
uv run wiso-steuer validate
uv run wiso-steuer sample close

# Authentifizierter 2025-ESt-Workflow
uv run wiso-steuer login
uv run wiso-steuer declarations list
uv run wiso-steuer declarations create --tax-year 2025 --tax-type EST

# Geschützte Schreibvorgänge: erst Diff-Vorschau (Default), dann --apply
uv run wiso-steuer set 'AA[M]\AA0001' 'Titel' 'Dr.'
uv run wiso-steuer set 'AA[M]\AA0001' 'Titel' 'Dr.' --apply
uv run wiso-steuer fill 'AA[M]\AA0001' '{"Vorname": "Max", "aa1_Titel": "Dr."}' --apply --allow-overwrite

# SteuerGPT fragen
uv run wiso-steuer gpt ask "Wo trage ich Handwerkerleistungen aus einer Nebenkostenabrechnung ein?" --ephemeral

# Speichern und Server-Lock sauber freigeben
uv run wiso-steuer declarations save --close
```

---

## Verfügbare MCP-Tools

| Kategorie | Tools |
| :--- | :--- |
| **Auth & Session** | `initiate_login`, `session_status` |
| **Erklärungen** | `list_declarations`, `create_declaration`, `open_declaration`, `save_declaration`, `close_declaration`, `migrate_previous_year`, `start_sample_declaration`, `browser_url` |
| **Navigation & Lesen** | `get_navigation`, `get_dialog`, `get_tax_value`, `validate_declaration`, `check_and_optimize`, `generate_preview_pdf` |
| **Schreiben (Guarded)** | `update_field`, `fill_fields`, `execute_action`, `post_edit`, `check_dialog`, `delete_table_rows` |
| **VaSt / ELSTER-Abruf** | `get_ast_status`, `get_ast_records`, `list_elster_certificates`, `fetch_vast_with_certificate` |
| **Steuer-Box & Belege** | `list_steuerbox_items`, `upload_receipt`, `assign_receipts_to_dialog` |
| **SteuerGPT** | `ask_steuer_gpt`, `list_steuer_gpt_chats`, `get_steuer_gpt_messages`, `delete_steuer_gpt_chat`, `search_steuer_gpt_dialogs` |

---

## Sicherheits- & Datenschutzkonzept

1. **Dry-Run by Default:** `update_field`, `fill_fields`, `set` und `fill` liefern standardmäßig nur eine Diff-Vorschau (`dry_run=True`), ohne Werte zu schreiben.
2. **VaSt-/Overwrite-Schutz:** Bereits befüllte Felder (z. B. aus dem VaSt-Steuer-Abruf oder der Vorjahresübernahme) werden mit `allow_overwrite=False` geschützt.
3. **Keine Abgabe-Endpunkte:** Alle verbindlichen Übermittlungs- und Formularabgabe-Endpunkte (`sendSignedElster`, `sendABA`, `generateForms`, `cancelABA`, `setABAFertigStatus`, `sendSupportingDocuments*`, `sendElsterForAssessmentDiva`) fehlen absichtlich im Client, im MCP-Server und in der CLI (automatisiert geprüft durch `tests/test_safety.py`).
4. **Lokaler Dateizugriff:** `upload_receipt` liest lokale Belegdateien zum Upload in die WISO Steuer-Box und `generate_preview_pdf` schreibt Vorschau-PDFs lokal — prüfe Tool-Aufrufe in Agent-Workflows immer kritisch.
5. **Datenschutz:** Steuerbelege enthalten hochsensible Daten (Steuer-ID, IBAN, Einkommen). Speichere Staging-Dateien (`*staging*.json`) und Belege niemals in Git-Repositories. Die `.gitignore` blockiert zusätzlich `.session/`, `.env*`, `*.pfx`, `*.p12`, `*.pem`, `*.steuer*`, `*.pdf`, `*.har`, `*.csv` und `*staging*.json`.

---

## Lizenz

MIT – siehe [LICENSE](LICENSE).
