"""Tests for MCP tool registration, error envelopes, and Typer CLI."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import httpx
from typer.testing import CliRunner

from wiso_steuer_mcp import session
from wiso_steuer_mcp.cli import app
from wiso_steuer_mcp.client import AuthExpiredError, RestState, WisoClient
from wiso_steuer_mcp.mcp_server import (
    create_declaration,
    fill_fields,
    generate_preview_pdf,
    get_search_keywords,
    list_declarations,
    mcp,
    search_wiso,
    session_status,
    update_field,
)


def test_expected_mcp_tools_registered() -> None:
    tools = set(mcp._tool_manager._tools.keys())
    expected = {
        "initiate_login",
        "session_status",
        "list_declarations",
        "create_declaration",
        "open_declaration",
        "save_declaration",
        "close_declaration",
        "migrate_previous_year",
        "start_sample_declaration",
        "get_navigation",
        "search_wiso",
        "get_search_keywords",
        "get_dialog",
        "update_field",
        "fill_fields",
        "execute_action",
        "post_edit",
        "check_dialog",
        "delete_table_rows",
        "get_tax_value",
        "validate_declaration",
        "check_and_optimize",
        "generate_preview_pdf",
        "browser_url",
        "get_ast_status",
        "get_ast_records",
        "list_elster_certificates",
        "fetch_vast_with_certificate",
        "list_steuerbox_items",
        "upload_receipt",
        "assign_receipts_to_dialog",
        "ask_steuer_gpt",
        "list_steuer_gpt_chats",
        "get_steuer_gpt_messages",
        "delete_steuer_gpt_chat",
        "search_steuer_gpt_dialogs",
    }
    assert expected.issubset(tools)


def test_mcp_returns_auth_expired_envelope_when_logged_out(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(session, "SESSION_ROOT", tmp_path)
    res = list_declarations()
    assert res["error"]["kind"] == "auth_expired"
    assert res["error"]["detail"]["login_tool"] == "initiate_login"


def test_mcp_create_declaration_flow(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(session, "SESSION_ROOT", tmp_path)

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/config.json":
            return httpx.Response(200, json={"global": {"versionColor": "livecluster"}, "2025": {"cluster": "33100"}})
        if request.url.path == "/version.json":
            return httpx.Response(200, json={"version": "34.1.0"})
        if request.url.path == "/web2026/version.json":
            return httpx.Response(200, json={"version": "33.10.2"})
        if request.url.path.endswith("/membership/setAgreement"):
            return httpx.Response(200, json={"result": True})
        if request.url.path.endswith("/customer/newTaxDeclaration"):
            body = json.loads(request.content.decode())
            assert body == {"taxYear": 2025, "taxType": "EST"}
            return httpx.Response(200, json={"id": 9876, "taxYear": 2025, "taxType": "EST"})
        if request.url.path.endswith("/customer/loadTaxDeclaration"):
            return httpx.Response(
                200,
                json={"taxDeclaration": {"id": 9876}, "dialogPath": "AA[M]\\AA0001"},
                headers={"reststate": json.dumps({"sessionId": "ed-sess-1"})},
            )
        return httpx.Response(404, text="unexpected")

    def fake_build_client(*, mode="management", product_year=None, persist=True):
        return WisoClient(
            mode=mode,
            product_year=product_year or 2026,
            rest_state=RestState(user_global_id="u1", buhl_ticket="t1"),
            app_secrets_cache={"management": "test-mgmt", "editor:2026": "test-ed"},
            transport=httpx.MockTransport(handler),
        )

    with patch.object(session, "build_client", side_effect=fake_build_client):
        res = create_declaration(tax_year=2025, tax_type="EST")

    assert res["declaration"]["id"] == 9876
    assert res["browser_url"] == "https://www.steuer-web.de/web2026/steuerfall/9876?new=1"
    assert res["loaded"]["dialogPath"] == "AA[M]\\AA0001"
    saved = session.load_state()
    assert saved["active_declaration"]["id"] == 9876
    assert saved["active_declaration"]["product_year"] == 2026


def test_cli_help_and_status(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(session, "SESSION_ROOT", tmp_path)
    runner = CliRunner()
    res = runner.invoke(app, ["--help"])
    assert res.exit_code == 0
    assert "declarations" in res.output
    assert "steuerbox" in res.output
    assert "gpt" in res.output

    st = runner.invoke(app, ["status"])
    assert st.exit_code == 0
    data = json.loads(st.output)
    assert data["logged_in"] is False
    assert session_status()["logged_in"] is False


def _dialog_fixture() -> dict:
    return {
        "dialogPath": "AA[M]\\AA0001",
        "title": "Persönliche Daten",
        "layout": {
            "paragraphs": [
                {
                    "title": "Allgemein",
                    "blockRows": [
                        {
                            "blocks": [
                                {
                                    "cells": [
                                        {
                                            "controls": [
                                                {
                                                    "name": "aa1_Vorname",
                                                    "type": "StringEdit",
                                                    "label": "Vorname",
                                                    "value": {"data": "Erika", "state": "ES_FILLED"},
                                                    "appearance": {"disable": False},
                                                },
                                                {
                                                    "name": "aa1_Titel",
                                                    "type": "AutoCompleteStringEdit",
                                                    "label": "Titel",
                                                    "value": {"data": {"cells": []}, "state": "ES_EMPTY"},
                                                    "appearance": {"disable": False},
                                                },
                                            ]
                                        }
                                    ]
                                }
                            ]
                        }
                    ],
                }
            ]
        },
    }


def _mock_editor_client(
    writes: list[dict],
    *,
    post_edit_on_control: str | None = None,
):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/config.json":
            return httpx.Response(
                200,
                json={"global": {"versionColor": "livecluster"}, "2025": {"cluster": "33100"}},
            )
        if request.url.path == "/version.json":
            return httpx.Response(200, json={"version": "34.1.0"})
        if request.url.path == "/web2026/version.json":
            return httpx.Response(200, json={"version": "33.10.2"})
        if request.url.path.endswith("/editor/getDialog"):
            return httpx.Response(200, json=_dialog_fixture())
        if request.url.path.endswith("/editor/updateValue"):
            body = json.loads(request.content.decode())
            writes.append(body)
            resp: dict = {"contextPath": body["dialogPath"], "taxAmount": 1234.0}
            if post_edit_on_control and body["controlName"] == post_edit_on_control:
                resp["postEdit"] = {"control": body["controlName"], "question": "Confirm?"}
            return httpx.Response(200, json=resp)
        return httpx.Response(404, text="unexpected")

    def fake_build_client(*, mode="management", product_year=None, persist=True):
        return WisoClient(
            mode=mode,
            product_year=product_year or 2026,
            rest_state=RestState(user_global_id="u1", buhl_ticket="t1", session_id="s1"),
            app_secrets_cache={"management": "test-mgmt", "editor:2026": "test-ed"},
            transport=httpx.MockTransport(handler),
        )

    return fake_build_client


def test_mcp_guarded_update_and_fill_fields(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(session, "SESSION_ROOT", tmp_path)
    writes: list[dict] = []

    with patch.object(session, "build_client", side_effect=_mock_editor_client(writes)):
        # Default dry_run=True resolves German label and performs no write
        dry = update_field("AA[M]\\AA0001", "Vorname", "Max")
        assert dry["ok"] is True
        assert dry["dry_run"] is True
        assert dry["has_overwrites"] is True
        assert dry["diffs"][0]["control_name"] == "aa1_Vorname"
        assert writes == []

        # Overwrite refused when allow_overwrite=False
        blocked = update_field(
            "AA[M]\\AA0001", "Vorname", "Max", dry_run=False, allow_overwrite=False
        )
        assert blocked["ok"] is False
        assert blocked["has_overwrites"] is True
        assert writes == []

        # Allowed when allow_overwrite=True, uses technical controlName
        applied = update_field(
            "AA[M]\\AA0001", "Vorname", "Max", dry_run=False, allow_overwrite=True
        )
        assert applied["ok"] is True
        assert writes[-1]["controlName"] == "aa1_Vorname"
        assert writes[-1]["value"] == "Max"

        # Batch fill_fields: dry run then write
        writes.clear()
        batch_dry = fill_fields(
            "AA[M]\\AA0001",
            {"Titel": "Dr.", "aa1_Vorname": "Max"},
        )
        assert batch_dry["dry_run"] is True
        assert writes == []

        batch_apply = fill_fields(
            "AA[M]\\AA0001",
            {"Titel": "Dr.", "aa1_Vorname": "Max"},
            dry_run=False,
            allow_overwrite=True,
        )
        assert batch_apply["ok"] is True
        assert len(writes) == 2
        assert writes[0]["controlName"] == "aa1_Titel"
        assert writes[0]["value"] == {"cells": [{"value": "Dr.", "text": "Dr."}]}

    # Pause cleanly on postEdit during batch fill_fields
    pause_writes: list[dict] = []
    with patch.object(
        session,
        "build_client",
        side_effect=_mock_editor_client(pause_writes, post_edit_on_control="aa1_Titel"),
    ):
        paused = fill_fields(
            "AA[M]\\AA0001",
            {"Titel": "Dr.", "aa1_Vorname": "Max"},
            dry_run=False,
            allow_overwrite=True,
        )
        assert paused["ok"] is True
        assert paused["paused_for_post_edit"]["control"] == "aa1_Titel"
        assert paused["remaining_fields"] == ["aa1_Vorname"]
        assert len(pause_writes) == 1


def test_cli_set_and_fill_guarded(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(session, "SESSION_ROOT", tmp_path)
    writes: list[dict] = []
    runner = CliRunner()

    with patch.object(session, "build_client", side_effect=_mock_editor_client(writes)):
        res_dry = runner.invoke(app, ["set", "AA[M]\\AA0001", "Vorname", "Max"])
        assert res_dry.exit_code == 0
        assert json.loads(res_dry.output)["dry_run"] is True
        assert writes == []

        res_refused = runner.invoke(
            app, ["set", "AA[M]\\AA0001", "Vorname", "Max", "--apply"]
        )
        assert res_refused.exit_code == 1
        assert json.loads(res_refused.output)["has_overwrites"] is True
        assert writes == []

        res_ok = runner.invoke(
            app,
            ["set", "AA[M]\\AA0001", "Vorname", "Max", "--apply", "--allow-overwrite"],
        )
        assert res_ok.exit_code == 0
        assert json.loads(res_ok.output)["ok"] is True
        assert len(writes) == 1

        res_fill = runner.invoke(
            app,
            ["fill", "AA[M]\\AA0001", '{"Titel": "Dr."}', "--apply"],
        )
        assert res_fill.exit_code == 0
        assert json.loads(res_fill.output)["ok"] is True
        assert writes[-1]["controlName"] == "aa1_Titel"


def test_preview_pdf_never_calls_generate_forms(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(session, "SESSION_ROOT", tmp_path)
    seen_paths: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/config.json":
            return httpx.Response(
                200,
                json={"global": {"versionColor": "livecluster"}, "2025": {"cluster": "33100"}},
            )
        if request.url.path == "/version.json":
            return httpx.Response(200, json={"version": "34.1.0"})
        if request.url.path == "/web2026/version.json":
            return httpx.Response(200, json={"version": "33.10.2"})
        seen_paths.append(request.url.path)
        assert "generateForms" not in request.url.path
        if request.url.path.endswith("/filing/downloadTaxDeclarationPreviewDocument"):
            return httpx.Response(200, content=b"%PDF-1.4\npreview")
        return httpx.Response(404, text="unexpected")

    def fake_build_client(*, mode="management", product_year=None, persist=True):
        return WisoClient(
            mode=mode,
            product_year=product_year or 2026,
            rest_state=RestState(user_global_id="u1", buhl_ticket="t1", session_id="s1"),
            app_secrets_cache={"management": "test-mgmt", "editor:2026": "test-ed"},
            transport=httpx.MockTransport(handler),
        )

    out_pdf = tmp_path / "preview.pdf"
    with patch.object(session, "build_client", side_effect=fake_build_client):
        res = generate_preview_pdf(output_path=str(out_pdf), document_type="VORSCHAU")

    assert res["bytes"] == len(b"%PDF-1.4\npreview")
    assert out_pdf.read_bytes().startswith(b"%PDF-")
    assert seen_paths == ["/cluster/33100/rest/filing/downloadTaxDeclarationPreviewDocument"]


def test_mcp_and_cli_search(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(session, "SESSION_ROOT", tmp_path)

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/config.json":
            return httpx.Response(
                200,
                json={"global": {"versionColor": "livecluster"}, "2025": {"cluster": "33100"}},
            )
        if request.url.path == "/version.json":
            return httpx.Response(200, json={"version": "34.1.0"})
        if request.url.path == "/web2026/version.json":
            return httpx.Response(200, json={"version": "33.10.2"})
        if request.url.path.endswith("/search/getSearchKeywords"):
            return httpx.Response(200, json=["Handwerker", "Handwerkerleistungen"])
        if request.url.path.endswith("/search/search"):
            types = [v for k, v in request.url.params.multi_items() if k == "type"]
            groups = []
            if "DIALOG" in types:
                groups.append(
                    {
                        "type": "DIALOG",
                        "entries": [
                            {
                                "title": "Handwerker",
                                "target": "SA[M]\\SA0055",
                                "breadcrumb": ["Allgemeine Ausgaben"],
                                "editingState": "ES_FILLED",
                            }
                        ],
                    }
                )
            if "HELP_ALL_ST" in types:
                groups.append(
                    {
                        "type": "HELP_ALL_ST",
                        "helpURL": "https://www.steuer-web.de/hilfe/allgemein/2026/",
                        "entries": [{"title": "Tipp", "target": "tricks/t.html"}],
                    }
                )
            return httpx.Response(200, json=groups)
        return httpx.Response(404, text="unexpected")

    def fake_build_client(*, mode="management", product_year=None, persist=True):
        rs = (
            RestState(user_global_id="u1", buhl_ticket="t1", session_id="s1")
            if mode == "editor"
            else RestState()
        )
        return WisoClient(
            mode=mode,
            product_year=product_year or 2026,
            rest_state=rs,
            app_secrets_cache={"management": "test-mgmt", "editor:2026": "test-ed"},
            transport=httpx.MockTransport(handler),
        )

    # Management mode (no active editor sessionId) attaches helpful note
    with patch.object(session, "build_client", side_effect=fake_build_client):
        mgmt_res = search_wiso("Handwerker")
        assert mgmt_res["mode"] == "management"
        assert "open_declaration" in mgmt_res["note"]
        assert mgmt_res["counts"] == {"HELP_ALL_ST": 1}

        kw_res = get_search_keywords("Handwerk")
        assert kw_res == {
            "term": "Handwerk",
            "count": 2,
            "keywords": ["Handwerker", "Handwerkerleistungen"],
        }

    # Editor mode (active sessionId) searches DIALOG/CONTENT without note
    session.save_state(
        rest_state=RestState(user_global_id="u1", buhl_ticket="t1", session_id="s1"),
        cookies=[],
    )
    runner = CliRunner()
    with patch.object(session, "build_client", side_effect=fake_build_client):
        ed_res = search_wiso("Handwerker", search_types=["DIALOG"])
        assert ed_res["mode"] == "editor"
        assert "note" not in ed_res
        assert ed_res["groups"][0]["entries"][0]["dialog_path"] == "SA[M]\\SA0055"

        cli_search = runner.invoke(app, ["search", "Handwerker", "--type", "DIALOG"])
        assert cli_search.exit_code == 0
        cli_data = json.loads(cli_search.output)
        assert cli_data["mode"] == "editor"
        assert cli_data["groups"][0]["entries"][0]["dialog_path"] == "SA[M]\\SA0055"

        cli_kw = runner.invoke(app, ["search-keywords", "Handwerk"])
        assert cli_kw.exit_code == 0
        assert json.loads(cli_kw.output)["keywords"] == ["Handwerker", "Handwerkerleistungen"]
