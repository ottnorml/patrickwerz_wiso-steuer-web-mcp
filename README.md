# wiso-steuer-web-mcp

Cross-platform **MCP server, CLI & reusable agent skill** over **WISO Steuer Web** (`steuer-web.de`)'s REST API for structured receipt preparation and draft tax return entry.

> **Haftungsausschluss / Disclaimer:** Dieses Projekt ist ein **inoffizielles, unabhängiges Open-Source-Werkzeug** und wird **weder von der Buhl Data Service GmbH noch von WISO Steuer unterstützt, gesponsert oder autorisiert** (*not affiliated with, endorsed by, or supported by Buhl Data Service GmbH / WISO Steuer*). Es nutzt undokumentierte Web-Endpunkte von `steuer-web.de`, die sich jederzeit ändern können und ggf. Nutzungsbedingungen unterliegen — Nutzung auf eigene Gefahr. Dieses Projekt leistet **keine Steuerberatung** im Sinne des StBerG. Alle Eingaben müssen vom Nutzer fachlich geprüft und manuell über `steuer-web.de` eingereicht werden; verbindliche ELSTER-/ABA- und Formularabgabe-Endpunkte sind technisch nicht implementiert.

> **Web vs. macOS Desktop:** Für eine lokale macOS-Desktop-Integration über die Apple Accessibility API (`SteuerMac`) siehe das verwandte Projekt [`tsgoff/wiso-steuer-mcp`](https://github.com/tsgoff/wiso-steuer-mcp). Dieses Repository steuert stattdessen die plattformübergreifende Web-App **WISO Steuer Web** (`steuer-web.de`) über deren REST-API an.

---

## Architektur (Draft-Only Safety)

**Aktuelle Grenzen:** Dry-Run und Overwrite-Schutz gelten nur für Feldänderungen; sie sind keine serverseitige Autorisierung. Auch Navigation, Musterfälle, Dialog-Commit und Speichern können Zustand verändern. Die lokale Session enthält Zugangsdaten im Klartext; Dateirechte allein sind kein vollständiger Schutz. Keine produktiven Steuerdaten oder autonomen Schreib-/Testabläufe verwenden, solange diese Grenzen nicht technisch abgesichert sind. Die Erstellung eines Steuerfalls kann derzeit automatisch eine Datenschutzvereinbarung bestätigen; Vereinbarungen direkt in WISO klären; bis zur technischen Korrektur keine automatische Steuerfallerstellung über CLI oder MCP. Bei unklarem Editorzustand nicht automatisch speichern oder entsperren; manuell in WISO prüfen.

```text
┌────────────────────────────────────────────────────────────────────┐
│  Schicht 1: Agent-Skill (skill/wiso-steuer-assistant)              │
│  PDFs / CSVs / Belege → Staging-JSON + Prüfreport (Human Review!)  │
└───────────────────────────────┬────────────────────────────────────┘
                                │ erst nach Nutzer-Freigabe
                                ▼
┌────────────────────────────────────────────────────────────────────┐
│  Schicht 2: MCP-Server & CLI (src/wiso_steuer_mcp/)                │
│  • dry_run=True als Default bei update_field / fill_fields       │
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

Die folgenden Befehle dokumentieren vorhandene Schnittstellen, keine Freigabe für produktive Ausführung. Online-Tests nur separat autorisiert und isoliert mit synthetischen Daten; die automatische Steuerfallerstellung ist bis zur Korrektur nicht empfohlen.

```bash
# Exploration gegen einen anonymen Online-Musterfall (ohne Login)
uv run wiso-steuer sample start --sample-type SINGLE
uv run wiso-steuer search "Handwerker" --type DIALOG
uv run wiso-steuer search-keywords "Abfind"
uv run wiso-steuer nav
uv run wiso-steuer nav --dialog-path AA
uv run wiso-steuer dialog 'AA[M]\AA0001'
uv run wiso-steuer tax-value
uv run wiso-steuer validate
uv run wiso-steuer sample close

# Authentifizierte Schnittstellen (keine automatische Anlage ausführen)
uv run wiso-steuer login
uv run wiso-steuer declarations list
# uv run wiso-steuer declarations create --tax-year 2025 --tax-type EST

# Geschützte Schreibvorgänge: erst Diff-Vorschau (Default), dann --apply
uv run wiso-steuer set 'AA[M]\AA0001' 'Titel' 'Dr.'
uv run wiso-steuer set 'AA[M]\AA0001' 'Titel' 'Dr.' --apply
uv run wiso-steuer fill 'AA[M]\AA0001' '{"Vorname": "Max", "aa1_Titel": "Dr."}' --apply --allow-overwrite

# SteuerGPT fragen
uv run wiso-steuer gpt ask "Wo trage ich Handwerkerleistungen aus einer Nebenkostenabrechnung ein?" --ephemeral

# Speichern und Server-Lock nur nach Prüfung und Freigabe auflösen
uv run wiso-steuer declarations save --close
```

---

## Verfügbare MCP-Tools

Alle 36 MCP-Tools spiegeln sich auch in der CLI (`uv run wiso-steuer ...`) wider. Verbindliche ELSTER-/ABA- oder Formularabgabe-Endpunkte sind absichtlich **nicht** enthalten.

### Auth & Session

| Tool | Typ | Beschreibung |
| :--- | :--- | :--- |
| `initiate_login(timeout_s?)` | Auth | Öffnet ein Chromium-Fenster unter `steuer-web.de/verwaltung` für Buhl-SSO + 2FA (non-blocking) |
| `session_status()` | Read | Prüft, ob die gespeicherte Buhl-Session gültig ist, und zeigt die aktive Erklärung |

### Erklärungen & Lebenszyklus

| Tool | Typ | Beschreibung |
| :--- | :--- | :--- |
| `list_declarations(tax_year?)` | Read | Listet alle Steuererklärungen im Buhl-Konto (optional nach Steuerjahr gefiltert) |
| `create_declaration(tax_year?, tax_type?, title?, open_after_create?)` | Write | Erstellt eine neue Erklärung (z. B. `2025 EST`) und öffnet sie optional direkt im Editor |
| `open_declaration(declaration_id, tax_year?, tax_type?, password?)` | Nav | Lädt eine bestehende Erklärung in eine aktive Server-Editor-Session (`browser_url` inklusive) |
| `save_declaration(close_session?)` | Write | Speichert die aktive Erklärung und gibt optional den Server-Lock frei (`close_session=True`) |
| `close_declaration(declaration_id, tax_year?, tax_type?)` | Write | Entsperrt/schließt eine Erklärung, die in einem anderen Browser oder Gerät geöffnet ist |
| `migrate_previous_year(source_declaration_id, target_tax_year?, target_tax_type?, title?)` | Write | Legt eine neue Erklärung durch Datenübernahme aus dem Vorjahr an |
| `start_sample_declaration(sample_type?, product_year?)` | Nav | Startet einen anonymen `Musterfall` (`SINGLE`, `MARRIED`, …) zur Online-Erkundung ohne Login; Seiteneffekte nicht verifiziert |
| `browser_url(declaration_id?, tax_year?, tax_type?)` | Read | Liefert die `steuer-web.de`-URL zur manuellen Endkontrolle und Abgabe im Browser |

### Navigation, Lesen & Prüfung

| Tool | Typ | Beschreibung |
| :--- | :--- | :--- |
| `get_navigation(dialog_path?)` | Read | Liest den Formular-Navigationsbaum (ohne Parameter: Wurzeln; mit z. B. `'AA'` den Teilbaum) |
| `search_wiso(term, search_types?, include_legal?, max_per_group?, include_info?)` | Read | Durchsucht die WISO-Suche nach Eingabemasken (`DIALOG`), erfassten Werten (`CONTENT` inkl. `control_name`), Hilfe, Musterschreiben & Videos |
| `get_search_keywords(term)` | Read | Liefert offizielle WISO-Suchvorschläge / Schlagwörter zur Autovervollständigung |
| `get_dialog(dialog_path, include_display_only?)` | Read | Liest alle Felder, deutschen Labels, Werte, `ComboBox`-Optionen und Plausis eines Dialogs |
| `get_tax_value(tax_value_type?)` | Read | Liest die live berechnete Erstattung / Nachzahlung (`END_BETRAG`, `GEMERKTER_ENDBETRAG`, `BESCHEIDBETRAG`) |
| `validate_declaration(validation_mode?)` | Read | Führt die Backend-Plausibilitäts- und ELSTER-Vorprüfung aus (`CHECK_AND_OPTIMIZE`, `FILING_ELSTER`, …) |
| `check_and_optimize()` | Read | Aggregiert „Prüfen und Optimieren": Fehler/Warnungen, Tipps, ungeprüfte Vorjahres-/VaSt-Dialoge (`ES_GENERATED`/`ES_VAST`), Deep Links & Steuer-Box |
| `generate_preview_pdf(output_path?, document_type?, for_partner?)` | Read | Lädt ausschließlich eine unverbindliche Entwurfs-PDF herunter (`VORSCHAU` oder `KLASSISCH_STEUERBERECHNUNG`) |

### Schreiben und Editor-Aktionen

| Tool | Typ | Beschreibung |
| :--- | :--- | :--- |
| `update_field(dialog_path, control_name, value, dry_run=True, allow_overwrite=False)` | Write (guarded) | Diff-Vorschau (`dry_run=True`) & Update eines Feldes per `control_name` oder deutschem Label |
| `fill_fields(dialog_path, fields, dry_run=True, allow_overwrite=False)` | Write (guarded) | Diff-Vorschau & Batch-Update mehrerer Felder; pausiert sauber bei `paused_for_post_edit` |
| `execute_action(dialog_path, control_name, action, parameter?)` | Action | Löst einen `ActionButton` / `LinkButton` oder eine Listenaktion in einem Dialog aus |
| `post_edit(dialog_path, control, user_answer="YES")` | Action | Bestätigt oder verwirft eine `postEdit`-Rückfrage (`YES`, `NO`, `DEFAULT`) nach `update_field`/`fill_fields` |
| `check_dialog(target_dialog_path?, button_id="ID_BTNOK")` | Nav | Committet/schließt den aktuellen Dialog auf dem Backend-Stack vor einem Maskenwechsel |
| `delete_table_rows(dialog_path, control_name, rows)` | Write | Löscht gezielte Zeilenindizes aus einem Tabellen-/Listen-Control |

### VaSt / Steuer-Abruf (eDaten)

| Tool | Typ | Beschreibung |
| :--- | :--- | :--- |
| `get_ast_status(steuer_id?, api_year?)` | Read | Prüft den Berechtigungsstatus des Steuer-Abrufs (VaSt / AST) |
| `get_ast_records(tax_year?, steuer_id?)` | Read | Listet abgerufene VaSt-Bescheinigungen (Lohnsteuerbescheinigungen, Vorsorge etc.) |
| `list_elster_certificates()` | Read | Listet hinterlegte `.pfx`-ELSTER-Zertifikate inkl. Ablaufdatum und PIN-Status (ohne Key-Blobs) |
| `fetch_vast_with_certificate(certificate_id?, accept_changes=False)` | Read / Write | Ruft eDaten per ELSTER-Zertifikat ab (`accept_changes=False` standardmäßig nur lesend) |

### Steuer-Box & Belege

| Tool | Typ | Beschreibung |
| :--- | :--- | :--- |
| `list_steuerbox_items(tax_year?, only_tax_relevant?)` | Read | Listet DMS-Dokumente und Buchungen in der WISO Steuer-Box |
| `upload_receipt(file_path, title?, tax_year?)` | Write | Lädt einen lokalen Beleg (PDF/Bild) in WISO DMS / Steuer-Box hoch |
| `assign_receipts_to_dialog(item_refs)` | Write | Verknüpft Steuer-Box-Einträge (`steuerBoxItemRefs`) mit dem aktuell geöffneten Editor-Dialog |

### SteuerGPT (`/steuerKi`)

| Tool | Typ | Beschreibung |
| :--- | :--- | :--- |
| `ask_steuer_gpt(question, chat_id?, dialog_path?, keep_chat=True)` | AI / Read | Stellt SteuerGPT eine Steuer- oder Navigationsfrage und liefert Antwort + strukturierte Quellen (`citations`) |
| `list_steuer_gpt_chats()` | Read | Listet bestehende SteuerGPT-Chats chronologisch (neueste zuerst) |
| `get_steuer_gpt_messages(chat_id)` | Read | Liest Nachrichten und Zitationen eines bestehenden SteuerGPT-Chats |
| `delete_steuer_gpt_chat(chat_id)` | Write | Löscht einen SteuerGPT-Chat anhand seiner `chat_id` |
| `search_steuer_gpt_dialogs(citation_context_paths?, section_context_paths?)` | Read | Löst `context_path` / `section_context_path` aus SteuerGPT-Zitationen in konkrete WISO-`dialogPath`s auf |

---

## SteuerGPT (`/steuerKi`) – So funktioniert's

`wiso-steuer-web-mcp` bindet den in WISO Steuer Web integrierten KI-Assistenten **SteuerGPT** direkt über die bestehende Buhl-Session an — es wird **kein separater LLM-API-Key** benötigt.

1. **Automatische Modus-Erkennung:** Ist eine Steuererklärung im Editor geladen (`sessionId` aktiv), fragt der Client SteuerGPT im `editor`-Kontext ab (und kann über `dialog_path` den aktuellen Dialog-Kontext per `/steuerKi/answers/chat/params` mitgeben). Ohne offene Erklärung läuft der Aufruf automatisch im allgemeinen `management`-Modus.
2. **Chat & SSE-Streaming:** `ask_steuer_gpt` legt einen neuen Chat an (oder führt einen bestehenden über `chat_id` fort), streamt die Antwort per Server-Sent Events (`text/event-stream`) von `/steuerKi/answers/chat/{chat_id}/message` und ruft anschließend die vollständige Nachricht inklusive `citations` (`title`, `document_type`, `context_path`, `section_context_path`, `url`) ab.
3. **Ephemeral-Modus für saubere Historie:** Mit `keep_chat=False` (CLI: `--ephemeral`) wird der temporäre Chat direkt nach Erhalt der Antwort automatisch wieder gelöscht, sodass der eigene SteuerGPT-Verlauf auf `steuer-web.de` übersichtlich bleibt.
4. **Von der SteuerGPT-Antwort direkt zum passenden Formular-Dialog:** Die in `citations` gelieferten Pfade (`context_path`, `section_context_path`) lassen sich direkt an `search_steuer_gpt_dialogs` übergeben, um den exakten WISO-`dialogPath` für `get_dialog` oder `fill_fields` zu ermitteln:

```bash
# Einmalige Frage stellen ohne Chat-Verlauf zu hinterlassen
uv run wiso-steuer gpt ask "Wo trage ich Handwerkerleistungen aus einer Nebenkostenabrechnung ein?" --ephemeral

# Vorhandene Chats einsehen und weiterführen
uv run wiso-steuer gpt chats
uv run wiso-steuer gpt messages <chat_id>

# Zitierte Kontextpfade in konkrete WISO-Dialogpfade auflösen
uv run wiso-steuer gpt search-dialogs --citation 'Sa_[M]\Sa0055_'

# Chat gezielt löschen
uv run wiso-steuer gpt delete <chat_id>
```

---

## Sicherheits- & Datenschutzkonzept

1. **Dry-Run by Default:** `update_field`, `fill_fields`, `set` und `fill` liefern standardmäßig nur eine Diff-Vorschau (`dry_run=True`), ohne explizite Feld-Updates; andere Seiteneffekte sind nicht ausgeschlossen.
2. **VaSt-/Overwrite-Schutz:** Bereits befüllte Felder (z. B. aus dem VaSt-Steuer-Abruf oder der Vorjahresübernahme) werden mit `allow_overwrite=False` geschützt.
3. **Keine Abgabe-Endpunkte:** Alle verbindlichen Übermittlungs- und Formularabgabe-Endpunkte (`sendSignedElster`, `sendABA`, `generateForms`, `cancelABA`, `setABAFertigStatus`, `sendSupportingDocuments*`, `sendElsterForAssessmentDiva`) fehlen absichtlich im Client, im MCP-Server und in der CLI (automatisiert geprüft durch `tests/test_safety.py`).
4. **Lokaler Dateizugriff:** `upload_receipt` liest lokale Belegdateien zum Upload in die WISO Steuer-Box und `generate_preview_pdf` schreibt Vorschau-PDFs lokal — prüfe Tool-Aufrufe in Agent-Workflows immer kritisch.
5. **Datenschutz:** Steuerbelege enthalten hochsensible Daten (Steuer-ID, IBAN, Einkommen). Speichere Staging-Dateien (`*staging*.json`) und Belege niemals in Git-Repositories. Die `.gitignore` blockiert zusätzlich `.session/`, `.env*`, `*.pfx`, `*.p12`, `*.pem`, `*.steuer*`, `*.pdf`, `*.har`, `*.csv` und `*staging*.json`.

---

## Entwicklung

Die [Entwicklungsrichtlinien](CONTRIBUTING.md) und die [Spezifikationen](specs/index.md) beschreiben die geplante Weiterentwicklung; die [Architekturdokumentation](docs/index.md) ergänzt sie. Die Benutzeranleitungen und der Runtime-Skill bleiben davon unabhängig.

## Lizenz

MIT – siehe [LICENSE](LICENSE).
