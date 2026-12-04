"""Unit tests for guardrails: label resolution, emptiness checks, wire coercion, and diffs."""

from __future__ import annotations

from wiso_steuer_mcp.guardrails import (
    build_fill_preview,
    is_effectively_empty,
    prepare_wire_value,
    resolve_control,
    values_equal,
)


def _sample_dialog() -> dict:
    return {
        "dialog_path": "AA[M]\\AA0001",
        "title": "Persönliche Daten",
        "controls": [
            {
                "control_name": "aa1_Vorname",
                "type": "StringEdit",
                "section": "Allgemein",
                "label": "Vorname *",
                "value": "Erika",
                "state": "ES_FILLED",
                "disabled": False,
            },
            {
                "control_name": "aa1_Titel",
                "type": "AutoCompleteStringEdit",
                "section": "Allgemein",
                "label": "Titel:",
                "value": None,
                "state": "ES_EMPTY",
                "disabled": False,
            },
            {
                "control_name": "aa1_Familienstand",
                "type": "ComboBox",
                "section": "Familienstand",
                "label": "Familienstand",
                "value": {"value": -1, "text": "bitte auswählen..."},
                "state": "ES_EMPTY",
                "disabled": False,
                "options": [
                    {"value": 1, "text": "ledig"},
                    {"value": 2, "text": "verheiratet"},
                ],
            },
            {
                "control_name": "az1a_Summe",
                "type": "EuroEdit",
                "section": "Summe",
                "label": "Summe Kosten",
                "value": 1800.00,
                "state": "ES_FILLED",
                "disabled": True,
            },
            # Duplicate label where only one is enabled
            {
                "control_name": "sa55a_Old",
                "type": "EuroEdit",
                "section": "Alt",
                "label": "Betrag",
                "value": None,
                "state": "ES_EMPTY",
                "disabled": True,
            },
            {
                "control_name": "sa55a_New",
                "type": "EuroEdit",
                "section": "Neu",
                "label": "Betrag",
                "value": None,
                "state": "ES_EMPTY",
                "disabled": False,
            },
            # Ambiguous enabled controls with the same label in different sections
            {
                "control_name": "dup_1",
                "type": "EuroEdit",
                "section": "Erster Abschnitt",
                "label": "Beitrag",
                "value": 10.0,
                "state": "ES_FILLED",
                "disabled": False,
            },
            {
                "control_name": "dup_2",
                "type": "EuroEdit",
                "section": "Zweiter Abschnitt",
                "label": "Beitrag",
                "value": 20.0,
                "state": "ES_FILLED",
                "disabled": False,
            },
        ],
    }


def test_is_effectively_empty() -> None:
    assert is_effectively_empty(None) is True
    assert is_effectively_empty("") is True
    assert is_effectively_empty("   ") is True
    assert is_effectively_empty("TT.MM.JJJJ") is True
    assert is_effectively_empty("bitte auswählen...") is True
    assert is_effectively_empty({"value": -1, "text": ""}) is True
    assert is_effectively_empty({"value": -1, "text": "bitte auswählen..."}) is True
    assert is_effectively_empty({"cells": [{"value": "", "text": ""}]}) is True
    assert is_effectively_empty("x", state="ES_EMPTY") is True

    assert is_effectively_empty("Erika") is False
    assert is_effectively_empty(0) is False
    assert is_effectively_empty(123.45) is False
    assert is_effectively_empty({"value": 1, "text": "ledig"}) is False


def test_resolve_control_variants() -> None:
    controls = _sample_dialog()["controls"]

    r1 = resolve_control(controls, "aa1_Vorname")
    assert r1["status"] == "ok" and r1["matched_by"] == "control_name"

    r2 = resolve_control(controls, "AA1_VORNAME")
    assert r2["status"] == "ok" and r2["control"]["control_name"] == "aa1_Vorname"

    r3 = resolve_control(controls, "Vorname")
    assert r3["status"] == "ok" and r3["matched_by"] == "label"
    assert r3["control"]["control_name"] == "aa1_Vorname"

    r4 = resolve_control(controls, "Titel")
    assert r4["status"] == "ok" and r4["control"]["control_name"] == "aa1_Titel"

    # Disabled vs enabled disambiguation picks the single enabled control
    r5 = resolve_control(controls, "Betrag")
    assert r5["status"] == "ok" and r5["control"]["control_name"] == "sa55a_New"

    # Multiple enabled controls with same label -> ambiguous
    r6 = resolve_control(controls, "Beitrag")
    assert r6["status"] == "ambiguous"
    assert len(r6["candidates"]) == 2

    # Disambiguated via section / label
    r7 = resolve_control(controls, "Zweiter Abschnitt / Beitrag")
    assert r7["status"] == "ok" and r7["matched_by"] == "section_label"
    assert r7["control"]["control_name"] == "dup_2"

    assert resolve_control(controls, "NichtVorhanden")["status"] == "not_found"


def test_prepare_wire_value_and_equality() -> None:
    controls = _sample_dialog()["controls"]
    titel = resolve_control(controls, "aa1_Titel")["control"]
    fam = resolve_control(controls, "aa1_Familienstand")["control"]

    assert prepare_wire_value(titel, "Dr.") == {
        "cells": [{"value": "Dr.", "text": "Dr."}]
    }
    assert prepare_wire_value(fam, "LEDIG") == {"value": 1, "text": "ledig"}
    assert prepare_wire_value(fam, "2") == {"value": 2, "text": "verheiratet"}
    assert prepare_wire_value(titel, 123) == 123

    assert values_equal(123.45, "123,45", "123,45") is True
    assert values_equal({"value": 1, "text": "ledig"}, "ledig", {"value": 1, "text": "ledig"}) is True
    assert values_equal("Erika", "Max", "Max") is False


def test_build_fill_preview() -> None:
    dlg = _sample_dialog()
    preview = build_fill_preview(
        dlg,
        {
            "Vorname": "Erika",  # unchanged
            "Titel": "Dr.",  # empty -> new write
            "Beitrag": 99.0,  # ambiguous
            "Summe Kosten": 4000.0,  # disabled
            "Unbekannt": "abc",  # missing
        },
    )
    assert preview["missing_fields"] == ["Unbekannt"]
    assert len(preview["ambiguous_fields"]) == 1
    assert len(preview["disabled_fields"]) == 1
    assert preview["has_errors"] is True
    assert preview["has_overwrites"] is False

    by_key = {d["requested_key"]: d for d in preview["diffs"]}
    assert by_key["Vorname"]["changed"] is False
    assert by_key["Vorname"]["overwrites_existing"] is False
    assert by_key["Titel"]["changed"] is True
    assert by_key["Titel"]["overwrites_existing"] is False
    assert by_key["Titel"]["wire_value"] == {"cells": [{"value": "Dr.", "text": "Dr."}]}

    overwrite_preview = build_fill_preview(dlg, {"Vorname": "Max"})
    assert overwrite_preview["has_errors"] is False
    assert overwrite_preview["has_overwrites"] is True
    assert overwrite_preview["overwrite_warnings"][0]["control_name"] == "aa1_Vorname"
