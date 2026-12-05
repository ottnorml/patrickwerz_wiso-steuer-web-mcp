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


def test_parse_search_results() -> None:
    raw = [
        {
            "type": "DIALOG",
            "entries": [
                {
                    "title": "Handwerker, Hilfen und Dienstleistungen ",
                    "target": None,
                    "breadcrumb": ["Allgemeine Ausgaben"],
                    "editingState": "ES_DEFAULT",
                    "info": "Nur Arbeitskosten absetzen.",
                    "entries": [
                        {
                            "title": "Sonnenweg 33",
                            "target": "SA[M]\\SA0055\\SA0055A{1@4}",
                            "editingState": "ES_FILLED",
                        },
                        {
                            "title": "Handwerker, Hilfen und Dienstleistungen ",
                            "target": "SA[M]\\SA0055",
                            "editingState": "ES_FILLED",
                        },
                    ],
                },
                {
                    "title": "Private Veräußerungen",
                    "target": "SO[M]\\SPE0000",
                    "breadcrumb": ["Andere Einnahmen"],
                    "editingState": "ES_DEFAULT",
                },
            ],
        },
        {
            "type": "CONTENT",
            "entries": [
                {
                    "title": "Max",
                    "target": "AA[M]\\AA0001#aa1_Name",
                    "breadcrumb": ["Persönliches"],
                    "editingState": "ES_FILLED",
                    "textBlock": {"headline": "Persönliche Daten"},
                }
            ],
        },
        {
            "type": "HELP_ALL_ST",
            "helpURL": "https://www.steuer-web.de/hilfe/allgemein/2026/",
            "entries": [
                {
                    "title": "PV Handwerker",
                    "target": "tricks/trick_pv.html",
                    "breadcrumb": ["Tipps und Tricks"],
                }
            ],
        },
        {
            "type": "TEMPLATES",
            "templatesURL": "https://www.steuer-web.de/hilfe/musterschreiben/",
            "entries": [],
        },
        {
            "type": "VIDEO",
            "videoURL": "https://www.steuer-web.de/hilfe/videos/2026/",
            "entries": [
                {
                    "title": "Steuerbonus",
                    "target": "35300",
                    "videoId": 35300,
                    "youTubeId": "abc123",
                }
            ],
        },
    ]

    parsed = parser.parse_search_results(raw, max_per_group=1, include_info=False)
    assert parsed["total_count"] == 5
    assert parsed["counts"] == {
        "DIALOG": 2,
        "CONTENT": 1,
        "HELP_ALL_ST": 1,
        "TEMPLATES": 0,
        "VIDEO": 1,
    }
    assert [g["type"] for g in parsed["groups"]] == [
        "DIALOG",
        "CONTENT",
        "HELP_ALL_ST",
        "VIDEO",
    ]

    dlg_group = parsed["groups"][0]
    assert dlg_group["label"] == "Eingabemasken"
    assert dlg_group["total"] == 2
    assert dlg_group["truncated"] is True
    assert len(dlg_group["entries"]) == 1
    parent = dlg_group["entries"][0]
    assert parent["dialog_path"] is None
    assert "info" not in parent
    assert len(parent["entries"]) == 2
    assert parent["entries"][0]["dialog_path"] == "SA[M]\\SA0055\\SA0055A{1@4}"

    content_entry = parsed["groups"][1]["entries"][0]
    assert content_entry["dialog_path"] == "AA[M]\\AA0001"
    assert content_entry["control_name"] == "aa1_Name"

    help_entry = parsed["groups"][2]["entries"][0]
    assert help_entry["url"] == "https://www.steuer-web.de/hilfe/allgemein/2026/tricks/trick_pv.html"

    video_entry = parsed["groups"][3]["entries"][0]
    assert video_entry["url"] == "https://www.steuer-web.de/hilfe/videos/2026/video/35300"
    assert video_entry["video_id"] == 35300
    assert video_entry["youtube_id"] == "abc123"

    with_info = parser.parse_search_results(raw, max_per_group=None, include_info=True)
    assert len(with_info["groups"][0]["entries"]) == 2
    assert with_info["groups"][0]["truncated"] is False
    assert with_info["groups"][0]["entries"][0]["info"] == "Nur Arbeitskosten absetzen."
    assert with_info["groups"][1]["entries"][0]["info"] == "Persönliche Daten"
