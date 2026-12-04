"""Safety guardrail tests ensuring ELSTER/ABA submission is impossible."""

from __future__ import annotations

import inspect
import re

from typer.testing import CliRunner

from wiso_steuer_mcp import client as client_mod
from wiso_steuer_mcp.cli import app
from wiso_steuer_mcp.mcp_server import mcp

FORBIDDEN_SUBMISSION_IDENTIFIERS = (
    "sendSignedElster",
    "sendABA",
    "generateForms",
    "generate_forms",
    "cancelABA",
    "setABAFertigStatus",
    "sendSupportingDocumentsElster",
    "sendSupportingDocumentsABA",
    "sendSupportingDocumentsFilingDocumentElster",
    "sendSupportingDocumentsFilingDocumentABA",
    "sendElsterForAssessmentDiva",
    "send_signed_elster",
    "send_aba",
    "submit_elster",
    "submit_declaration",
)


def test_no_submission_methods_on_client() -> None:
    attrs = set(dir(client_mod.WisoClient))
    for forbidden in FORBIDDEN_SUBMISSION_IDENTIFIERS:
        assert forbidden not in attrs


def test_no_submission_endpoints_called_in_client_source() -> None:
    src = inspect.getsource(client_mod)
    # Strip docstring so documentation mentioning what was omitted doesn't trigger.
    body = src.split('"""', 2)[-1]
    for ep in (
        "sendSignedElster",
        "sendABA",
        "generateForms",
        "cancelABA",
        "setABAFertigStatus",
        "sendSupportingDocumentsElster",
        "sendSupportingDocumentsABA",
        "sendSupportingDocumentsFilingDocumentElster",
        "sendSupportingDocumentsFilingDocumentABA",
        "sendElsterForAssessmentDiva",
    ):
        assert ep not in body


def test_no_submission_tools_in_mcp_or_cli() -> None:
    tool_names = set(mcp._tool_manager._tools.keys())
    for forbidden in FORBIDDEN_SUBMISSION_IDENTIFIERS:
        assert forbidden not in tool_names

    runner = CliRunner()
    res = runner.invoke(app, ["--help"])
    assert res.exit_code == 0
    for forbidden in FORBIDDEN_SUBMISSION_IDENTIFIERS:
        assert forbidden not in res.output


def test_no_hardcoded_app_secrets_in_client_source() -> None:
    assert not hasattr(client_mod, "MANAGEMENT_APP_SECRET")
    assert not hasattr(client_mod, "EDITOR_APP_SECRET")
    src = inspect.getsource(client_mod)
    assert re.search(r"\b(MANAGEMENT|EDITOR)_APP_SECRET\b", src) is None
