---
name: wiso-steuer-assistant
description: >-
  Bereitet deutsche Steuerbelege (Lohnsteuerbescheinigungen, Elterngeldbescheide,
  Nebenkostenabrechnungen, Bank-Steuerbescheinigungen, Riester/Vorsorge,
  Handwerkerrechnungen, Kita-Kosten) strukturiert auf und trägt freigegebene Werte
  nach Prüfung der aktuellen Sicherheitsgrenzen über den WISO-Steuer-Web-MCP-Server (`wiso-steuer-mcp`) bzw. die CLI ein.
  Aktivieren, wenn Steuerdokumente ausgewertet, auf Plausibilität geprüft oder
  über WISO Steuer Web als Entwurf erfasst und optimiert werden sollen.
---

# WISO Steuer Assistant (Beleg-Staging + kontrollierte WISO-Steuer-Web-Befüllung)

Dieser Skill trennt die Arbeit strikt in **zwei Schichten**:
1. **Beleg-Extraktion, Klassifizierung & Prüfreport** (unabhängig vom Editor, nachvollziehbar, Human-in-the-Loop)
2. **Kontrolliertes Befüllen in WISO Steuer Web** über die Tools von `wiso-steuer-mcp` (mit `dry_run=True` für Feldänderungen, Overwrite-/VaSt-Schutz und ohne jede ELSTER-Übermittlung)

> **Wichtiger Hinweis:** Dieser Skill leistet **keine Steuerberatung** im Sinne des StBerG. Er hilft bei der technischen Strukturierung, Plausibilitätsprüfung und Datenerfassung. Die fachliche Prüfung und Abgabe erfolgen immer manuell durch den Nutzer auf `steuer-web.de`.

---

## Sicherheits- & Datenschutzregeln (immer einhalten)

**Aktuelle Grenzen:** Der MCP-Server erzwingt noch keine unabhängige Freigabe für alle Operationen. Die lokale Session speichert Zugangsdaten im Klartext; auch scheinbar lesende Editor-Aufrufe und anonyme Musterfälle können Zustand verändern. Keine produktiven Steuerdaten oder autonomen Schreib-/Testabläufe verwenden, solange diese Grenzen nicht technisch abgesichert sind. Beschränke dich auf lokale Belegaufbereitung oder separat autorisierte, isolierte Tests mit synthetischen Daten. Prüfe Seiteneffekte und Zustimmung vor jedem zustandsverändernden Aufruf; im Zweifel abbrechen und manuell in WISO prüfen. Dies sind Nutzungsregeln, keine serverseitigen Garantien.

1. **Keine sensiblen Daten in Git-Repos:** Speichere `steuer-staging-YYYY.json` oder heruntergeladene Beleg-PDFs niemals innerhalb eines Git-Repositories, sondern nur in einem privaten lokalen Ordner oder temporären Arbeitsverzeichnis.
2. **Bestehende Erklärungen schützen:** Verändere produktive/laufende Steuerfälle niemals ungefragt. Auch `create_declaration`, `migrate_previous_year` und `start_sample_declaration` können Zustand verändern. Keine produktiven Kopien für Tests. `create_declaration` kann derzeit eine Datenschutzvereinbarung automatisch bestätigen. Bis zur technischen Korrektur nicht automatisch aufrufen; Vereinbarungen direkt vom Nutzer in WISO klären lassen.
3. **Steuer-Abruf (VaSt) zuerst prüfen:** Prüfe vor der manuellen Eingabe von Lohnsteuer-, Versicherungs- oder Rentenmeldungen mit `get_ast_status` und `get_ast_records`, ob eDaten abrufbar sind. Falls VaSt-Werte vorliegen, nutze Belege primär zum **Abgleich**.
4. **Dry-Run & VaSt-/Overwrite-Schutz:**
   - Rufe `fill_fields` und `update_field` **immer zuerst mit `dry_run=True`** auf (Standard) und zeige dem Nutzer den Diff (`old_value → new_value`) inklusive eventueller `overwrite_warnings`.
   - Setze `dry_run=False` erst nach ausdrücklicher Freigabe.
   - Setze `allow_overwrite=True` nur, wenn bereits befüllte Felder (z. B. aus VaSt oder Vorjahresübernahme) gezielt ersetzt werden sollen.
5. **Keine Abgabe (weder ELSTER/ABA noch Formularabgabe), kein Lock zurücklassen:**
   - `wiso-steuer-mcp` enthält absichtlich **keine** ELSTER-/ABA-Sende-Endpunkte und **kein** `generateForms` (klassische Formularabgabe); `generate_preview_pdf` nutzt ausschließlich die unverbindliche Vorschau (`downloadTaxDeclarationPreviewDocument`).
   - `save_declaration(close_session=True)` speichert Daten, bevor die Session geschlossen wird. Nur bei geprüftem Zustand und ausdrücklicher Freigabe ausführen. Im Fehlerfall oder bei unklarem Lock nicht automatisch speichern, schließen oder entsperren; Nutzer zur manuellen Prüfung in WISO auffordern.
6. **Datenschutz in Ausgaben:** Gib in Chat-Antworten niemals ungekürzte Steuer-IDs, IBANs oder vollständige Wohnadressen aus.

---

## Workflow in 5 Phasen

Die Online-Schritte sind nur im Rahmen der oben genannten Grenzen für separat autorisierte, isolierte Tests zulässig. Keine eigenständige Anmeldung, Steuerfallöffnung oder Speicherung ohne die erforderliche Freigabe.

### Phase 1: Bestand, Auth & Steuer-Abruf prüfen
1. Prüfe `session_status()` (bei abgelaufener Session `initiate_login()` starten und auf Buhl-SSO/2FA warten).
2. Prüfe mit `list_declarations(tax_year=...)`, welche Fälle existieren und ob ggf. das Vorjahr per `migrate_previous_year(...)` in eine neue Entwurfskopie übernommen werden soll.
3. Prüfe ELSTER Steuer-Abruf mit `get_ast_status()` und `get_ast_records(tax_year=...)` sowie hinterlegte `.pfx`-Zertifikate über `list_elster_certificates()` / `fetch_vast_with_certificate()` (plus ggf. `list_steuerbox_items()`).

### Phase 2: Belege extrahieren & klassifizieren
Lies alle verfügbaren Dokumente (z. B. über `fileee`, lokale PDFs, CSVs) und ordne die Beträge gemäß [references/mapping-guide.md](./references/mapping-guide.md) in das Schema aus [references/schema.md](./references/schema.md) ein:
- **Lohnsteuerbescheinigung (Anlage N / Vorsorge):** Zeilen 3–34 exakt übernehmen (inkl. Anzahl `U`, steuerfreie AG-Leistungen, RV/KV/PV/AV).
- **Lohnersatzleistungen (Elterngeld, ALG I, Krankengeld):** Aus Bescheiden mit Zeitraum und Zuflussprinzip (§ 11 EStG) erfassen; bei Jahreswechsel auf **tatsächliches Bank-Zuflussdatum** hinweisen.
- **Nebenkostenabrechnung & Handwerker (§ 35a EStG) vs. Arbeitszimmer:**
  - Bei häuslichem Arbeitszimmer zuerst reale Wohnfläche prüfen und Doppelabzug vermeiden: Nur den **Nicht-Arbeitszimmer-Flächenanteil** in § 35a ansetzen und bei gemeinsamem Haushalt den vereinbarten Haushaltsanteil (z. B. 50 %) anwenden.
  - Immer Lohn-/Fahrt-/Geräteanteil von Materialkosten trennen; unbare Zahlung prüfen.
- **Kapitalerträge (Anlage KAP), Riester/Vorsorge (§ 92 EStG / Sonderausgaben), Kita-/Betreuungskosten, Werbungskosten:** Nach Beleglage erfassen und Vorjahresübernahmen (z. B. veraltete Sparer-Pauschbeträge) als `needs_review` markieren.

### Phase 3: Staging & Prüfreport vor dem Schreiben
Erstelle für den Nutzer eine kompakte Prüftabelle (gruppiert nach WISO-Bereich) und speichere optional die `steuer-staging-YYYY.json` außerhalb des Git-Repos:
- Spalten: **Belegquelle**, **Zeitraum/Datum**, **Betrag (EUR)**, **WISO-Dialog / Feld**, **Status (`ready` / `needs_review` / `vast_check`)**
- Offene Rückfragen gebündelt aufführen (z. B. Zuflussdatum, Aufteilung im Haushalt, fehlende Bankbescheinigung).

**Auch bei isolierten Tests sind Änderungen nur nach ausdrücklicher Freigabe des konkreten Vorgangs zulässig. Keine Ausnahme für autonome Testkopien.**

### Phase 4: WISO Steuer Web inspizieren & Dialog-Stack sauber führen
1. Öffne den Ziel-Steuerfall mit `open_declaration(declaration_id=...)`.
2. Nutze bei unbekannten oder im Themenbaum ausgeblendeten Bereichen zuerst `search_wiso(term, search_types=["DIALOG", "CONTENT"])` (und ggf. `get_search_keywords(term)`), um passende `dialog_path`s und bereits erfasste Felder (`control_name`) direkt zu finden, bevor du den Baum über `get_navigation(dialog_path=...)` abläufst oder `ask_steuer_gpt` bemühst; lade die Zielmaske anschließend mit `get_dialog(dialog_path)`.
3. **Wichtig für die Editor-Logik von WISO Steuer Web:**
   - `check_dialog(button_id="ID_BTNOK")` kann Änderungen übernehmen. Vor dem Wechsel zu einem Geschwister- oder Unterdialog nur nach Prüfung und Freigabe ausführen.
   - Bei verschachtelten `ListBox`-/`SubWin`-Dialogen nur bei geprüftem und freigegebenem Zustand erst den Kinddialog, dann den Elterndialog schließen.
   - Auch `get_dialog` kann neue Einträge erzeugen. Neue Einträge in einer `ListBox` (z. B. `SA[M]\SA0055\SA0055A`, `EL[M]\EA0008\EA0008A`) lassen sich häufig direkt über `get_dialog("<parent>\\<child>")` anlegen.

### Phase 5: Dry-Run-Diff, Schreiben, Prüfen-und-Optimieren-Schleife & Vorschau-PDF
1. Führe pro Dialog zuerst `fill_fields(dialog_path, fields, dry_run=True)` (oder `update_field(..., dry_run=True)`) aus. Felder können über den technischen `control_name` **oder** das deutsche Feld-Label (`"Vorname"`, `"Abschnitt / Label"`) adressiert werden.
2. Prüfe `missing_fields`, `ambiguous_fields`, `disabled_fields` und `overwrite_warnings`.
3. Schreibe erst nach Bestätigung mit `dry_run=False` (und `allow_overwrite=True` nur falls Überschreiben gewünscht). Reagiere auf ein eventuelles `paused_for_post_edit` mit `post_edit(...)`.
4. **Prüfen-und-Optimieren-Schleife (`check_and_optimize`):**
   - Schließe offene Dialoge mit `check_dialog()` nur nach Prüfung und Freigabe; prüfe `get_tax_value("END_BETRAG")` und rufe `check_and_optimize()` auf.
   - Arbeite alle `errors_and_warnings`, `tips_and_hints` sowie `unchecked_migrated_dialogs` (`ES_GENERATED` – z. B. Vorjahres-Krankenkassenbeiträge, Riester-Kinderzulage, Betreuungskosten) gezielt gegen echte Belege ab (ohne ungesicherte Annahmen zu erfinden!).
   - Rufe danach erneut `check_and_optimize()` und `validate_declaration("FILING_ELSTER")` auf, um die Bereinigung zu verifizieren.
5. Erzeuge die Entwurfs-PDFs mit `generate_preview_pdf(document_type="VORSCHAU")` (und optional `KLASSISCH_STEUERBERECHNUNG`).
6. Speichere und entsperre den Fall mit `save_declaration(close_session=True)` nur nach Prüfung und ausdrücklicher Freigabe. Bei Fehlern oder unklarem Zustand keine automatische Speicherung oder Entsperrung; zur manuellen Kontrolle in WISO auffordern. Gib `browser_url(declaration_id=...)` an den Nutzer zurück, sofern der Aufruf ohne unzulässige Seiteneffekte möglich ist.

---

## Referenzdateien
- Standardisiertes Staging-JSON-Schema: [references/schema.md](./references/schema.md)
- Zuordnungs-, Dialogpfad- & Plausibilitätsleitfaden: [references/mapping-guide.md](./references/mapping-guide.md)
