# Standardisiertes Steuer-Staging-Schema (`steuer-staging-YYYY.json`)

Dieses Zwischenformat trennt die Dokumenten-Aufbereitung sauber von den REST-Schreibvorgängen über `wiso-steuer-mcp`.

> **Datenschutz:** Speichere diese Datei niemals in einem öffentlichen oder geteilten Git-Repository (`*staging*.json` ist zwar per `.gitignore` ausgeschlossen, gehört aber grundsätzlich in einen privaten Ordner).

## Beispielstruktur

```json
{
  "schema_version": "1.1",
  "tax_year": 2025,
  "wiso_product_year": 2026,
  "created_at": "2026-03-15T10:00:00+01:00",
  "ast_status": {
    "permission_status": "offen",
    "records_fetched": 0,
    "source_fallback": "lokale PDF-Belege / DMS"
  },
  "lohnsteuerbescheinigungen": [
    {
      "source_id": "doc:lohnsteuer-2025",
      "employer": "Musterfirma GmbH",
      "period": "01.01.–31.12.2025",
      "anzahl_u": 1,
      "tax_class": "1",
      "target_dialog": "NWFLSTB[M]\\EA0001\\EA0001A{1@2}",
      "fields": {
        "3_bruttoarbeitslohn": 55000.00,
        "4_lohnsteuer": 11200.00,
        "5_solidaritaetszuschlag": 0.00,
        "17_steuerfreie_ag_leistungen": 300.00,
        "22a_rv_ag": 5115.00,
        "23a_rv_an": 5115.00,
        "24a_kv_ag": 4015.00,
        "24c_pv_ag": 935.00,
        "25_kv_an": 4500.00,
        "26_pv_an": 1100.00,
        "27_av_an": 715.00
      },
      "status": "ready"
    }
  ],
  "lohnersatzleistungen": [
    {
      "source_id": "doc:elterngeld-2025",
      "type": "Elterngeld nach dem BEEG",
      "period_from": "01.01.2025",
      "period_to": "30.06.2025",
      "amount_eur": 5400.00,
      "target_dialog": "EL[M]\\EA0008\\EA0008A{1@1}",
      "status": "needs_review",
      "review_question": "Zuflussdatum von Lebensmonat 1 (Dezember Vorjahr) anhand Bankauszug prüfen."
    }
  ],
  "arbeitszimmer": {
    "target_dialog": "SONST[M]\\AZ0030\\AZ0001\\AZ0001A{1@1}",
    "total_area_sqm": 80.0,
    "office_share_pct": 15.0,
    "deductible_amount_eur": 1800.00,
    "status": "ready"
  },
  "haushaltsnahe_und_handwerker_35a": [
    {
      "source_id": "doc:nebenkosten-2025",
      "type": "Nebenkosten-Abrechnung",
      "provider": "Muster Hausverwaltung GmbH",
      "target_dialog": "SA[M]\\SA0055\\SA0055A{1@1}",
      "non_office_share_pct": 85.0,
      "household_split_pct": 50.0,
      "services_100pct_eur": 400.00,
      "services_claimed_eur": 170.00,
      "craftsman_100pct_eur": 300.00,
      "craftsman_claimed_eur": 127.50,
      "status": "ready",
      "notes": "Arbeitszimmer-Anteil (15 %) herausgerechnet, gemeinsamer Haushalt hälftig angesetzt."
    }
  ],
  "vorsorge_und_riester": [
    {
      "source_id": "doc:riester-2025",
      "provider": "Muster Versicherung AG",
      "contract_no": "VERTRAG-000001",
      "amount_eur": 120.00,
      "target_dialog": "SA[M]\\SA0070\\SA0040\\SA0043\\SA0043A{1@1}",
      "status": "ready"
    }
  ],
  "kapitalertraege_kap": [],
  "kinderbetreuung": [],
  "open_questions": [
    "Elterngeld LM 1: Bankeingang Vorjahr oder Steuerjahr?",
    "Sparer-Pauschbetrag anhand der Jahressteuerbescheinigungen 2025 prüfen.",
    "Kita-/Betreuungskosten 2025 ergänzen."
  ]
}
```

## Format-Konventionen für WISO Steuer Web (REST-Backend)
- **Zahlen / Beträge:** JSON-Floats (z. B. `120.00`, `55000.00`) oder numerische Strings – `guardrails.prepare_wire_value` / `values_equal` erkennen beides (inkl. deutscher Kommaschreibweise im Diff-Vergleich).
- **ComboBoxen:** In `fill_fields` / `update_field` genügt entweder der exakte deutsche Optionstext (z. B. `"Nebenkosten-Abrechnung"`) oder der numerische Wert; `prepare_wire_value` wandelt automatisch in `{"value": ..., "text": ...}` um.
- **AutoCompleteStringEdit:** Einfache Strings werden automatisch in `{"cells": [{"value": "...", "text": "..."}]}` konvertiert.
- **Daten:** `TT.MM.JJJJ` (z. B. `"01.01.2025"`).
- **Status-Werte:** `ready` | `needs_review` | `vast_check` | `entered`.
