"""Tests for WISO dialog, navigation, tax value, and validation parsers."""

from __future__ import annotations

from wiso_steuer_mcp import parser


def test_parse_navigation() -> None:
    raw = {
        "title": "Root",
        "dialogPath": None,
        "targetType": "DIALOG",
        "editingState": "NONE",
        "hasData": True,
        "hasChildren": True,
        "childrenLoaded": True,
        "children": [
            {
                "title": "Persönliches",
                "dialogPath": "AA",
                "targetType": "OVERVIEW",
                "editingState": "FILLED",
                "hasData": True,
                "hasChildren": True,
                "childrenLoaded": False,
                "children": [],
            }
        ],
    }
    parsed = parser.parse_navigation(raw)
    assert parsed["title"] == "Root"
    assert len(parsed["children"]) == 1
    assert parsed["children"][0]["dialog_path"] == "AA"


def test_parse_dialog_extracts_labels_options_and_values() -> None:
    raw = {
        "dialogPath": "AA[M]\\AA0001",
        "level0DialogPath": "AA",
        "title": "Persönliche Daten",
        "state": "ES_FILLED",
        "complete": True,
        "hasData": True,
        "taxAmount": 1234.0,
        "layout": {
            "paragraphs": [
                {
                    "title": "Familienstand",
                    "blockRows": [
                        {
                            "blocks": [
                                {
                                    "cells": [
                                        {
                                            "controls": [
                                                {
                                                    "name": "blockHeader_001",
                                                    "type": "StaticText",
                                                    "text": "Familienstand",
                                                    "appearance": {"necessarySymbol": True},
                                                }
                                            ]
                                        },
                                        {
                                            "controls": [
                                                {
                                                    "name": "aa1_Familienstand",
                                                    "type": "ComboBox",
                                                    "label": "",
                                                    "value": {
                                                        "state": "EDITED",
                                                        "data": {"value": 0, "text": "ledig"},
                                                    },
                                                    "content": {
                                                        "dataTableLink": {
                                                            "rows": [
                                                                {"cells": [{"value": 0, "text": "ledig"}]},
                                                                {"cells": [{"value": 1, "text": "verheiratet"}]},
                                                            ]
                                                        }
                                                    },
                                                    "appearance": {"disable": False, "necessarySymbol": False},
                                                    "plausis": [],
                                                }
                                            ]
                                        },
                                    ]
                                }
                            ]
                        },
                        {
                            "blocks": [
                                {
                                    "cells": [
                                        {
                                            "controls": [
                                                {
                                                    "name": "blockHeader_014",
                                                    "type": "StaticText",
                                                    "text": "Nachname",
                                                },
                                                {
                                                    "name": "aa1_Name",
                                                    "type": "AutoCompleteStringEdit",
                                                    "label": "",
                                                    "value": {
                                                        "state": "EDITED",
                                                        "data": {
                                                            "cells": [{"value": "Mustermann", "text": "Mustermann"}],
                                                            "rowHash": 123,
                                                        },
                                                    },
                                                    "appearance": {"disable": False, "necessarySymbol": True},
                                                },
                                            ]
                                        }
                                    ]
                                }
                            ]
                        },
                    ],
                }
            ]
        },
        "buttonConfiguration": [{"btnId": "ID_BTNOK", "text": "OK", "visible": True, "enabled": True}],
        "dialogPlausis": [],
    }

    parsed = parser.parse_dialog(raw)
    assert parsed["dialog_path"] == "AA[M]\\AA0001"
    assert len(parsed["controls"]) == 2

    combo = parsed["controls"][0]
    assert combo["control_name"] == "aa1_Familienstand"
    assert combo["label"] == "Familienstand"
    assert combo["value"] == {"value": 0, "text": "ledig"}
    assert len(combo["options"]) == 2

    name_ctrl = parsed["controls"][1]
    assert name_ctrl["control_name"] == "aa1_Name"
    assert name_ctrl["label"] == "Nachname"
    assert name_ctrl["value"] == "Mustermann"
    assert name_ctrl["required"] is True


def test_parse_tax_value_and_validation() -> None:
    tv = parser.parse_tax_value({"taxAmount": 1234.0, "steuerpflichtiger": 1234.0, "partner": None})
    assert tv == {"tax_amount": 1234.0, "taxpayer": 1234.0, "partner": None, "currency": "EUR"}

    val = parser.parse_validation(
        {
            "hasBlockingError": True,
            "validationResults": [
                {
                    "source": "VALIDATE_DATA",
                    "controlName": "aa1_IdentifikationsnummerString",
                    "result": {
                        "name": "testIDNummer",
                        "textBlock": {
                            "headline": "ELSTER meldet:",
                            "details": {
                                "sections": [
                                    {"children": [{"value": "Test-ID verwendet."}]}
                                ]
                            },
                        },
                        "ownerInfo": {"owner": "TAXPAYER"},
                    },
                }
            ],
        }
    )
    assert val["has_blocking_error"] is True
    assert val["count"] == 1
    assert "Test-ID verwendet." in val["items"][0]["message"]


def test_extract_nested_text_block_and_parse_check_and_optimize() -> None:
    raw_val = {
        "hasBlockingError": False,
        "validationResults": [
            {
                "source": "VALIDATE_DATA",
                "controlName": "ki1_hatRiesterKinderzulage",
                "result": {
                    "type": "warning",
                    "name": "w_riester",
                    "ignored": False,
                    "destinations": [
                        {"dlg": "AA[M]\\KI0000\\KI0001{1@1}", "db": "Ki_[M]", "dialogTitle": "Kind 1"}
                    ],
                    "textBlock": {
                        "headline": "Keine Angaben zur Kinderzulage",
                        "details": {
                            "sections": [
                                {
                                    "children": [
                                        {
                                            "value": {
                                                "sections": [
                                                    {"children": [{"value": "Innerer Hinweis."}]}
                                                ]
                                            }
                                        }
                                    ]
                                }
                            ]
                        },
                    },
                },
            },
            {
                "source": "VALIDATE_DATA",
                "controlName": "ea1a_Lohnsteuer",
                "result": {
                    "type": "tip",
                    "ignored": False,
                    "textBlock": {"headline": "Lohnsteuer hoch"},
                },
            },
        ],
    }
    res = parser.parse_check_and_optimize(
        raw_val,
        generated_dialogs=[
            {"dialogPath": "SA[M]\\SA0001\\SA0005", "dialogTitle": "Musterkasse", "contextPath": "Sa_[M]"}
        ],
        vast_dialogs=[],
        deep_links={
            "options": [
                {"links": [{"identifier": "COVER_LETTER", "label": "Anschreiben", "dialogPath": "FA[M]\\CL"}]}
            ]
        },
        steuerbox_items=[{"id": 1}],
    )
    assert res["has_blocking_error"] is False
    assert res["counts"]["errors_and_warnings"] == 1
    assert res["counts"]["tips_and_hints"] == 1
    assert res["counts"]["unchecked_migrated_dialogs"] == 1
    assert res["counts"]["unassigned_steuerbox_items"] == 1
    warn = res["errors_and_warnings"][0]
    assert warn["dialog_path"] == "AA[M]\\KI0000\\KI0001{1@1}"
    assert "Innerer Hinweis." in warn["message"]
    assert "{'sections'" not in warn["message"]
    assert res["deep_link_options"][0]["dialog_path"] == "FA[M]\\CL"
