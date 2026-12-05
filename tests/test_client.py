"""Transport-mocked unit tests for WisoClient, RestState, and error mapping."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from wiso_steuer_mcp.client import (
    AuthExpiredError,
    ENV_EDITOR_APP_SECRET,
    ENV_MANAGEMENT_APP_SECRET,
    MANAGEMENT_APP_ID,
    PasswordRequiredError,
    RestState,
    SEARCH_TYPES_EDITOR_ADDITIONAL,
    SEARCH_TYPES_EDITOR_DEFAULT,
    SEARCH_TYPES_MANAGEMENT,
    SessionConflictError,
    WisoClient,
    WisoError,
    product_year_for_type,
)

SAMPLE_CONFIG = {
    "name": "live",
    "global": {"versionColor": "livecluster", "wsBackend": False},
    "2025": {"cluster": "33100"},
    "2026": {"cluster": "34010"},
}


def test_product_year_for_type() -> None:
    assert product_year_for_type("EST", 2025) == 2026
    assert product_year_for_type("UST", 2025) == 2026
    assert product_year_for_type("FREIBETRAG", 2025) == 2025
    assert product_year_for_type("FSE", 2025) == 2025
    assert product_year_for_type("VA", 2025) == 2025


def test_rest_state_rotation_and_headers() -> None:
    seen: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/":
            return httpx.Response(200, text='<script src="main-mgmt.js"></script>')
        if request.url.path == "/main-mgmt.js":
            return httpx.Response(
                200,
                text='class S{constructor(){this.appId=`RIA_LANDING`,this.appSecret=`mgmt-secret-test`}}',
            )
        if request.url.path == "/web2026/":
            return httpx.Response(200, text='<script src="main-ed.js"></script>')
        if request.url.path == "/web2026/main-ed.js":
            return httpx.Response(
                200,
                text='class E{constructor(){this.appId=`RIA_EDITOR_${y}`,this.appSecret="editor-secret-test"}}',
            )
        if request.url.path == "/config.json":
            return httpx.Response(200, json=SAMPLE_CONFIG)
        if request.url.path == "/version.json":
            return httpx.Response(200, json={"version": "34.1.0-test"})
        if request.url.path == "/web2026/version.json":
            return httpx.Response(200, json={"version": "33.10.2-test"})
        seen.append(
            {
                "path": request.url.path,
                "restState": json.loads(request.headers["restState"]),
                "clientId": request.headers["clientId"],
                "AppVersionColor": request.headers.get("AppVersionColor"),
            }
        )
        if request.url.path == "/cluster/33100/rest/customer/loadTaxDeclaration":
            return httpx.Response(
                200,
                json={"taxDeclaration": {"id": 42}},
                headers={
                    "reststate": json.dumps(
                        {
                            "userGlobalId": "user-123",
                            "buhlTicket": "ticket-abc",
                            "sessionId": "sess-999",
                        }
                    )
                },
            )
        return httpx.Response(200, json={"ok": True})

    state_changes = 0

    def on_change(_: WisoClient) -> None:
        nonlocal state_changes
        state_changes += 1

    rs = RestState(user_global_id="user-123", buhl_ticket="ticket-abc")
    with WisoClient(
        mode="management",
        product_year=2026,
        rest_state=rs,
        transport=httpx.MockTransport(handler),
        on_state_change=on_change,
    ) as client:
        client.get_tax_years()
        assert client.rest_state.app_id == MANAGEMENT_APP_ID
        assert client.rest_state.app_secret == "mgmt-secret-test"

        client.load_tax_declaration(42, product_year=2026)
        assert client.rest_state.app_id == "RIA_EDITOR_2026"
        assert client.rest_state.app_secret == "editor-secret-test"
        assert client.rest_state.session_id == "sess-999"
        # Triggered on mgmt secret discovery, loadTaxDeclaration response, and editor secret discovery
        assert state_changes >= 2

        client.get_tax_value()
        last = seen[-1]
        assert last["path"] == "/cluster/33100/rest/editor/getTaxValue"
        assert last["restState"]["sessionId"] == "sess-999"
        assert last["restState"]["appSecret"] == "editor-secret-test"
        assert last["clientId"] == "web.e.33.10.2-test"
        assert last["AppVersionColor"] == "livecluster"


def test_error_mapping() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/config.json":
            return httpx.Response(200, json=SAMPLE_CONFIG)
        if request.url.path == "/version.json":
            return httpx.Response(200, json={"version": "34.1.0"})
        if "419" in str(request.url):
            return httpx.Response(419, json={"errorText": "Session timeout"})
        if "410" in str(request.url):
            return httpx.Response(410, json={"errorText": "Taken over"})
        if "452" in str(request.url):
            return httpx.Response(452, json={"errorText": "Password required"})
        return httpx.Response(200, json={})

    rs = RestState(user_global_id="u1", buhl_ticket="t1", session_id="s1")
    with WisoClient(
        mode="editor",
        product_year=2026,
        rest_state=rs,
        app_secrets_cache={"editor:2026": "test-ed-secret"},
        transport=httpx.MockTransport(handler),
    ) as client:
        with pytest.raises(AuthExpiredError) as exc_419:
            client.get_dialog("419")
        assert exc_419.value.envelope()["error"]["detail"]["login_tool"] == "initiate_login"

        with pytest.raises(SessionConflictError):
            client.get_dialog("410")

        with pytest.raises(PasswordRequiredError):
            client.get_dialog("452")


def test_editor_requires_session_id() -> None:
    with WisoClient(
        mode="editor",
        config_cache=SAMPLE_CONFIG,
        versions_cache={"fv": "34.1.0", "web2026": "33.10.2"},
    ) as client:
        with pytest.raises(WisoError, match="No active editor sessionId"):
            client.get_dialog("AA[M]\\AA0001")


def test_download_preview_pdf_params() -> None:
    seen: list[tuple[str, dict[str, str]]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append((request.url.path, dict(request.url.params)))
        return httpx.Response(200, content=b"%PDF-1.7\npreview")

    rs = RestState(user_global_id="u1", buhl_ticket="t1", session_id="s1")
    with WisoClient(
        mode="editor",
        product_year=2026,
        rest_state=rs,
        config_cache=SAMPLE_CONFIG,
        versions_cache={"fv": "34.1.0", "web2026": "33.10.2"},
        app_secrets_cache={"editor:2026": "test-ed-secret"},
        transport=httpx.MockTransport(handler),
    ) as client:
        pdf_default = client.download_preview_pdf()
        assert pdf_default == b"%PDF-1.7\npreview"
        assert seen[-1][0] == "/cluster/33100/rest/filing/downloadTaxDeclarationPreviewDocument"
        assert seen[-1][1]["type"] == "VORSCHAU"
        assert seen[-1][1]["forPartner"] == "false"
        assert seen[-1][1]["withCertificate"] == "false"
        assert seen[-1][1]["additionByMail"] == "false"

        pdf_calc = client.download_preview_pdf(document_type="KLASSISCH_STEUERBERECHNUNG")
        assert pdf_calc == b"%PDF-1.7\npreview"
        assert seen[-1][1]["type"] == "KLASSISCH_STEUERBERECHNUNG"


def test_steuer_gpt_sse_stream_and_cleanup() -> None:
    from wiso_steuer_mcp import parser

    calls: list[tuple[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.method, request.url.path))
        if request.url.path.endswith("/steuerKi/answers/chat/params"):
            return httpx.Response(200, json={"contextTitle": "Einkommensteuer 2025"})
        if request.method == "POST" and request.url.path.endswith("/steuerKi/answers/chat"):
            return httpx.Response(200, json={"id": "chat-42", "name": "Test"})
        if request.method == "POST" and request.url.path.endswith("/steuerKi/answers/chat/chat-42/message"):
            sse = (
                "event: waitingForFirstChunk\n"
                "data: Ich suche in deinen Unterlagen...\n\n"
                "event: header\n"
                "data: msg-99\n\n"
                "event: message\n"
                "data: Hallo \n\n"
                "event: message\n"
                "data: \"Welt!\"\n\n"
            ).encode("utf-8")
            return httpx.Response(
                200,
                content=sse,
                headers={
                    "Content-Type": "text/event-stream",
                    "X-Message-Id": "msg-99",
                },
            )
        if request.method == "GET" and request.url.path.endswith("/steuerKi/answers/chat/chat-42/message/msg-99"):
            return httpx.Response(
                200,
                json={
                    "id": "msg-99",
                    "role": "assistant",
                    "content": "Hallo Welt!",
                    "citations": [
                        {
                            "title": "Handwerker § 35a",
                            "document_type": "WISO",
                            "contextPath": "Sa_[M]\\Sa0055_",
                        }
                    ],
                },
            )
        if request.method == "DELETE" and request.url.path.endswith("/steuerKi/answers/chat/chat-42"):
            return httpx.Response(200, json={"deleted": True})
        return httpx.Response(404, text="unexpected")

    rs = RestState(user_global_id="u1", buhl_ticket="t1")
    with WisoClient(
        mode="management",
        product_year=2026,
        rest_state=rs,
        config_cache=SAMPLE_CONFIG,
        versions_cache={"fv": "34.1.0", "web2026": "33.10.2"},
        app_secrets_cache={"management": "test-mgmt-secret"},
        transport=httpx.MockTransport(handler),
    ) as client:
        res = parser.run_ask_steuer_gpt(client, "Hallo?", keep_chat=False)

    assert res["chat_id"] == "chat-42"
    assert res["kept_chat"] is False
    assert res["message_id"] == "msg-99"
    assert res["answer"] == "Hallo Welt!"
    assert res["waiting_messages"] == ["Ich suche in deinen Unterlagen..."]
    assert res["citations"][0]["context_path"] == "Sa_[M]\\Sa0055_"
    assert ("DELETE", "/cluster/33100/rest/steuerKi/answers/chat/chat-42") in calls


def test_user_agent_forwarded_on_rest_and_sse(tmp_path: Path, monkeypatch) -> None:
    from wiso_steuer_mcp import session

    monkeypatch.setattr(session, "SESSION_ROOT", tmp_path)
    ua = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/145.0.0.0"
    rs = RestState(user_global_id="u1", buhl_ticket="t1")
    session.save_state(rest_state=rs, cookies=[], user_agent=ua)
    # Subsequent save_state without user_agent preserves the captured one
    session.save_state(rest_state=rs, cookies=[])
    assert session.load_state()["user_agent"] == ua

    with session.build_client(mode="management") as built:
        assert built.user_agent == ua
        assert built._http.headers.get("User-Agent") == ua

    seen_ua: list[str | None] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_ua.append(request.headers.get("user-agent"))
        if request.url.path == "/config.json":
            return httpx.Response(200, json=SAMPLE_CONFIG)
        if request.url.path == "/version.json":
            return httpx.Response(200, json={"version": "34.1.0"})
        if request.url.path.endswith("/steuerKi/answers/chat/c1/message"):
            return httpx.Response(
                200,
                content=b"event: message\ndata: OK\n\n",
                headers={"Content-Type": "text/event-stream"},
            )
        return httpx.Response(200, json={"taxYears": [2025]})

    with WisoClient(
        mode="management",
        product_year=2026,
        rest_state=rs,
        user_agent=ua,
        app_secrets_cache={"management": "test-mgmt-secret"},
        transport=httpx.MockTransport(handler),
    ) as client:
        client.get_tax_years()
        client.send_steuer_gpt_message("c1", "Test?")

    assert len(seen_ua) >= 3
    assert all(val == ua for val in seen_ua)


def test_runtime_app_secret_discovery_and_session_cache(
    tmp_path: Path, monkeypatch
) -> None:
    from wiso_steuer_mcp import session

    monkeypatch.setattr(session, "SESSION_ROOT", tmp_path)
    bundle_hits: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/":
            return httpx.Response(200, text='<script src="/main-abc.js"></script>')
        if request.url.path == "/main-abc.js":
            bundle_hits.append(request.url.path)
            return httpx.Response(
                200,
                text='const cfg=()=>{this.appId="RIA_LANDING",this.appSecret="dyn-mgmt-123"}',
            )
        if request.url.path == "/web2026/":
            return httpx.Response(200, text='<script src="main-def.js"></script>')
        if request.url.path == "/web2026/main-def.js":
            bundle_hits.append(request.url.path)
            return httpx.Response(
                200,
                text='const ed=()=>{this.appId=`RIA_EDITOR_${p}`,this.appSecret=`dyn-ed-456`}',
            )
        if request.url.path == "/config.json":
            return httpx.Response(200, json=SAMPLE_CONFIG)
        if request.url.path == "/version.json":
            return httpx.Response(200, json={"version": "34.1.0"})
        if request.url.path == "/web2026/version.json":
            return httpx.Response(200, json={"version": "33.10.2"})
        if request.url.path.endswith("/customer/getTaxYears"):
            return httpx.Response(200, json=[2025])
        if request.url.path.endswith("/customer/startSampleSession"):
            return httpx.Response(
                200,
                json={"ok": True},
                headers={"reststate": json.dumps({"sessionId": "samp-1"})},
            )
        return httpx.Response(404, text="unexpected")

    rs = RestState(user_global_id="u1", buhl_ticket="t1")
    session.save_state(rest_state=rs, cookies=[])

    # Simulate session.build_client persistence with mocked transport
    data = session.load_state()
    with WisoClient(
        mode="management",
        product_year=2026,
        rest_state=RestState.from_dict(data.get("rest_state")),
        app_secrets_cache=data.get("app_secrets") or {},
        transport=httpx.MockTransport(handler),
        on_state_change=lambda c: session.save_state(
            rest_state=c.rest_state,
            cookies=c.export_cookies(),
            app_secrets=c.app_secrets_cache,
        ),
    ) as client:
        client.get_tax_years()
        client.start_sample_session("SINGLE", product_year=2026)

    saved = session.load_state()
    assert saved["app_secrets"] == {
        "management": "dyn-mgmt-123",
        "editor:2026": "dyn-ed-456",
    }
    assert bundle_hits == ["/main-abc.js", "/web2026/main-def.js"]

    # Rehydrating from state.json reuses cached secrets without fetching bundles again
    bundle_hits.clear()
    rehydrated = session.build_client(mode="editor", product_year=2026)
    try:
        assert rehydrated.app_secrets_cache == saved["app_secrets"]
        assert rehydrated.rest_state.app_secret == "dyn-ed-456"
    finally:
        rehydrated.close()
    assert bundle_hits == []


def test_app_secret_env_var_override(monkeypatch) -> None:
    monkeypatch.setenv(ENV_MANAGEMENT_APP_SECRET, "env-mgmt-secret")
    monkeypatch.setenv(ENV_EDITOR_APP_SECRET, "env-editor-secret")

    seen_headers: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/config.json":
            return httpx.Response(200, json=SAMPLE_CONFIG)
        if request.url.path == "/version.json":
            return httpx.Response(200, json={"version": "34.1.0"})
        if request.url.path == "/web2026/version.json":
            return httpx.Response(200, json={"version": "33.10.2"})
        seen_headers.append(json.loads(request.headers["restState"]))
        return httpx.Response(200, json={"ok": True})

    with WisoClient(
        mode="management",
        product_year=2026,
        rest_state=RestState(user_global_id="u1", buhl_ticket="t1"),
        transport=httpx.MockTransport(handler),
    ) as client:
        client.get_tax_years()
        assert seen_headers[-1]["appSecret"] == "env-mgmt-secret"
        client.set_mode("editor", product_year=2026)
        client.rest_state.session_id = "s1"
        client.get_tax_value()
        assert seen_headers[-1]["appSecret"] == "env-editor-secret"


def test_app_secret_discovery_failure_raises() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/config.json":
            return httpx.Response(200, json=SAMPLE_CONFIG)
        if request.url.path == "/version.json":
            return httpx.Response(200, json={"version": "34.1.0"})
        if request.url.path == "/":
            return httpx.Response(200, text='<script src="/main-empty.js"></script>')
        if request.url.path == "/main-empty.js":
            return httpx.Response(200, text="console.log('no secrets here');")
        return httpx.Response(404)

    with WisoClient(
        mode="management",
        product_year=2026,
        transport=httpx.MockTransport(handler),
    ) as client:
        with pytest.raises(WisoError, match="Could not discover WISO management appSecret"):
            client.get_tax_years()


def test_search_and_keywords() -> None:
    calls: list[tuple[str, list[tuple[str, str]]]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/config.json":
            return httpx.Response(200, json=SAMPLE_CONFIG)
        if request.url.path == "/version.json":
            return httpx.Response(200, json={"version": "34.1.0"})
        if request.url.path == "/web2026/version.json":
            return httpx.Response(200, json={"version": "33.10.2"})
        calls.append((request.url.path, list(request.url.params.multi_items())))
        if request.url.path.endswith("/search/getSearchKeywords"):
            return httpx.Response(200, json=["Handwerker", "Handwerkerleistungen"])
        if request.url.path.endswith("/search/search"):
            return httpx.Response(200, json=[{"type": "DIALOG", "entries": []}])
        return httpx.Response(404)

    with WisoClient(
        mode="editor",
        product_year=2026,
        rest_state=RestState(session_id="s1"),
        app_secrets_cache={"management": "m", "editor:2026": "e"},
        transport=httpx.MockTransport(handler),
    ) as client:
        assert client.search("   ") == []
        assert client.get_search_keywords("   ") == []
        assert calls == []

        kw = client.get_search_keywords(" Handwerk ")
        assert kw == ["Handwerker", "Handwerkerleistungen"]
        assert calls[-1][0] == "/cluster/33100/rest/search/getSearchKeywords"
        assert ("term", "Handwerk") in calls[-1][1]

        res = client.search("Handwerker")
        assert res == [{"type": "DIALOG", "entries": []}]
        types_sent = [v for k, v in calls[-1][1] if k == "type"]
        assert types_sent == list(SEARCH_TYPES_EDITOR_DEFAULT)

        client.search("Handwerker", include_legal=True)
        types_legal = [v for k, v in calls[-1][1] if k == "type"]
        assert types_legal == list(SEARCH_TYPES_EDITOR_DEFAULT + SEARCH_TYPES_EDITOR_ADDITIONAL)

        client.search("Handwerker", search_types=[" dialog ", "CONTENT"])
        types_custom = [v for k, v in calls[-1][1] if k == "type"]
        assert types_custom == ["DIALOG", "CONTENT"]

        with pytest.raises(WisoError, match="Unsupported search type"):
            client.search("Handwerker", search_types=["INVALID_TYPE"])
        with pytest.raises(WisoError, match="at least one valid search type"):
            client.search("Handwerker", search_types=["   "])

    with WisoClient(
        mode="management",
        product_year=2026,
        app_secrets_cache={"management": "m"},
        transport=httpx.MockTransport(handler),
    ) as mgmt_client:
        mgmt_client.search("Einspruch")
        types_mgmt = [v for k, v in calls[-1][1] if k == "type"]
        assert types_mgmt == list(SEARCH_TYPES_MANAGEMENT)
