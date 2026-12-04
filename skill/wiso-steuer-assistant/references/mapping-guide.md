# Mapping-, Dialogpfad- & Plausibilitätsleitfaden (WISO Steuer Web)

## 1. Bewährte Dialogpfade in WISO Steuer Web (ESt 2025 / Produktjahr 2026)

| Bereich | Typischer Dialogpfad | Hinweise |
| :--- | :--- | :--- |
| **Persönliche Daten** | `AA[M]\AA0001` | Stammdaten, Anschrift, Familienstand, Religion |
| **Lohnsteuerbescheinigung** | `NWFLSTB[M]\EA0001\EA0001A{1@1}` | Pro Bescheinigung ein Eintrag (`{1@1}`, `{1@2}`, …) |
| **Lohnersatzleistungen-Schalter** | `NWFEK[M]\NWF0002[0]` | `nwf2_EinkuenfteErsatzFuerEinkommen = 1` aktivieren, sonst wird `EL` nicht berücksichtigt |
| **Lohnersatzleistungen (Elterngeld etc.)** | `EL[M]\EA0008\EA0008A{1@1}` | Neuer Eintrag über `get_dialog("EL[M]\\EA0008\\EA0008A")` |
| **Häusliches Arbeitszimmer** | `SONST[M]\AZ0030\AZ0001\AZ0001A{1@1}` | Wohnfläche (`az1a_Wohnflaeche`) steuert prozentualen Abzug vs. 1.260 € Pauschale |
| **Haushaltsnahe DL & Handwerker (§ 35a)** | `SA[M]\SA0055\SA0055A{1@1}` | Für `Nebenkosten-Abrechnung`: `sa55a_Rechnungsart = 3`, `ArtEingabeHausgeld = 0` |
| **Riester-Beiträge (§ 92 EStG)** | `SA[M]\SA0070\SA0040\SA0043\SA0043A{1@1}` | Vertragsnr., Anbieternr., Zertifizierungsnr., gezahlte Beiträge |

*(Tipp: Konkrete Pfade immer vorab über `get_navigation()` und `get_dialog()` verifizieren, da Indexnummern wie `{1@2}` je nach Vorjahresübernahme variieren.)*

---

## 2. Fachliche Mapping-Regeln für häufige Belege

### Lohnsteuerbescheinigung (Anlage N / Vorsorge)
- **VaSt-Check zuerst:** Wenn `get_ast_records` Treffer liefert, niemals blind überschreiben (`allow_overwrite=False`), sondern abgleichen.
- **Wichtige Zeilen:** Zeile 3 (Brutto), Zeilen 4–6 (LSt/SolZ/KiSt), Zeile 17/18/20 (steuerfreie AG-Leistungen), Zeilen 22a/23a (RV), 24a/24c (KV/PV AG), 25–27 (KV/PV/AV AN), Anzahl `U` (Unterbrechungen wie Elternzeit).

### Nebenkostenabrechnung & Handwerker (§ 35a EStG)
- **Haushaltsnahe Dienstleistungen (§ 35a Abs. 2):** Gartenpflege, Hauswart/Hausmeister, Hausreinigung, Winterdienst, Schädlingsbekämpfung.
- **Handwerkerleistungen (§ 35a Abs. 3):** Wartung/Prüfung/Reparatur (z. B. Aufzugwartung/-TÜV, Brandschutz-/RWA-Wartung, Dachwartung, Starkstrom, Rauchwarnmelder-Prüfung, Heizungswartung). **Nur Arbeits-/Fahrt-/Gerätekosten inkl. MwSt., kein Material!**
- **Kein Doppelabzug mit Arbeitszimmer:** Kostenanteile, die bereits im häuslichen Arbeitszimmer als Werbungskosten abgezogen wurden, dürfen nicht zusätzlich unter § 35a angesetzt werden. Formel:  
  `Abzugsfähiger Betrag = Wohnungsanteil × (1 − Arbeitszimmeranteil) × Haushaltsanteil`
- **Zahlungsart:** Unbare Zahlung / Verrechnung über Nebenkostenabrechnung erforderlich (keine Barzahlung).

### Bank- & Broker-Steuerbescheinigungen (Anlage KAP)
- Vorjahresübernahmen oft veraltet → prüfen, ob Summe der genutzten Sparer-Pauschbeträge `1.000 €` (Einzel) bzw. `2.000 €` (Zusammenveranlagung) nicht übersteigt (WISO wirft sonst eine Warnung bei `kv1_Sparerpauschbetrag`).
- Prüfen: Ausländische Kapitalerträge (Erklärungspflicht!), nicht genutzter Pauschbetrag, Verlustbescheinigung (Antrag bis 15.12.), Günstigerprüfung.

### Kontoauszüge & Einzelbelege
- **Abfluss-/Zuflussprinzip (§ 11 EStG):** Maßgeblich ist das Zahlungsdatum auf dem Konto, nicht das Rechnungs- oder Bescheiddatum (besonders wichtig bei Jahreswechsel wie Elterngeld LM 1).
- **Arbeitsmittel:** GWG-Grenze `800 € netto` (`952 € brutto`); Computer-Hard-/Software ggf. 1 Jahr Nutzungsdauer (BMF). Privaten Nutzungsanteil erfragen.
- **Spenden (§ 10b):** Bis 300 € genügt vereinfachter Nachweis, darüber Zuwendungsbestätigung.

---

## 3. Technische Eigenheiten des WISO-Steuer-Web-Backends

1. **Dialog-Stack (`check_dialog`):** Immer `check_dialog(button_id="ID_BTNOK")` aufrufen, bevor ein anderer Top-Level- oder Geschwisterdialog geöffnet wird.
2. **Schreibgeschützte Summenfelder:** Zusammenfassende `EuroEdit`-Felder (`disabled: true`) lassen sich nicht direkt ändern; stattdessen die zugrundeliegenden `ListBox`-Kinddialoge (`...A{1@1}`) befüllen.
3. **`post_edit`-Rückfragen:** Batch-Writes mit `fill_fields` stoppen automatisch bei `paused_for_post_edit`, damit der Agent zuerst `post_edit(dialog_path, control, user_answer="YES"|"NO")` klären kann.
4. **Steuerberechnung & Validierung:** Nach größeren Änderungen immer `get_tax_value("END_BETRAG")` prüfen und vor Abschluss sowohl `CHECK_AND_OPTIMIZE` als auch `FILING_ELSTER` laufen lassen.
