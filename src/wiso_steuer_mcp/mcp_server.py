"""MCP server over WISO Steuer Web's internal REST API (draft-only).

Run: ``python -m wiso_steuer_mcp.mcp_server`` (stdio)

Safety guardrail:
    This server intentionally exposes ZERO filing/submission tools
    (no ``sendSignedElster``, no ``sendABA``, no ``sendSupportingDocuments*``).
    An agent can create, populate, validate, and preview a complete tax return
    draft, then hand back a ``browser_url`` so a human reviews and submits it
    in ``steuer-web.de``.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Callable, Optional

from mcp.server import MCPServer

from . import guardrails, parser, session
from .client import DEFAULT_BASE_URL, WisoError, product_year_for_type

# httpx logs every request at INFO; on stdio that pollutes stderr/protocol logs.
logging.getLogger("httpx").setLevel(logging.WARNING)

mcp = MCPServer(
    "wiso-steuer",
    instructions=(
        "Draft-only MCP server over WISO Steuer Web's REST API. "
        "Use `search_wiso` to quickly locate form dialogs (`DIALOG`) or already-entered values (`CONTENT`), "
        "and always inspect a dialog with `get_dialog` before editing. Both `update_field` and "
        "`fill_fields` default to `dry_run=True` (diff preview) with "
        "`allow_overwrite=False` (protects existing VaSt / prior entries), and "
        "accept either technical `control_name` or German field labels."
    ),
)


def _guarded(fn: Callable[[], dict[str, Any]]) -> dict[str, Any]:
    try:
        return fn()
    except WisoError as exc:
        return exc.envelope()


@mcp.tool()
def initiate_login(timeout_s: int = 300) -> dict[str, Any]:
    """Open a Chromium window at steuer-web.de/verwaltung for Buhl SSO + 2FA login.

    Non-blocking: returns immediately while the user completes login in the
    browser window. Poll ``session_status`` until ``logged_in`` and ``valid``
    are True.
    """
    return _guarded(lambda: session.start_login(timeout_s=timeout_s))


@mcp.tool()
def session_status() -> dict[str, Any]:
    """Check whether a stored Buhl SSO session is live, plus active declaration info."""
    return _guarded(session.status)


@mcp.tool()
def list_declarations(tax_year: Optional[int] = None) -> dict[str, Any]:
    """List tax declarations in the logged-in Buhl account (optionally filtered by tax_year)."""

    def _run() -> dict[str, Any]:
        with session.build_client(mode="management") as client:
            res = client.get_tax_declarations(tax_year=tax_year)
        return res if isinstance(res, dict) else {"taxDeclarations": res}

    return _guarded(_run)


@mcp.tool()
def create_declaration(
    tax_year: int = 2025,
    tax_type: str = "EST",
    title: Optional[str] = None,
    open_after_create: bool = True,
) -> dict[str, Any]:
    """Create a new tax declaration (e.g. 2025 EST) and optionally open its editor session."""

    def _run() -> dict[str, Any]:
        py = product_year_for_type(tax_type, tax_year)
        with session.build_client(mode="management", product_year=py) as client:
            try:
                client.set_agreement("DATENSCHUTZ", agreed_to_newsletters=False)
            except WisoError:
                pass
            created = client.new_tax_declaration(
                tax_year=tax_year, tax_type=tax_type, title=title
            )
            decl_id = created.get("id")
            out: dict[str, Any] = {
                "declaration": created,
                "browser_url": f"{DEFAULT_BASE_URL}/web{py}/steuerfall/{decl_id}?new=1",
            }
            if open_after_create and decl_id is not None:
                loaded = client.load_tax_declaration(int(decl_id), product_year=py)
                session.set_active_declaration(
                    {
                        "id": decl_id,
                        "tax_year": tax_year,
                        "tax_type": tax_type,
                        "product_year": py,
                        "sample": False,
                    }
                )
                out["loaded"] = loaded
            return out

    return _guarded(_run)


@mcp.tool()
def open_declaration(
    declaration_id: int,
    tax_year: int = 2025,
    tax_type: str = "EST",
    password: Optional[str] = None,
) -> dict[str, Any]:
    """Load an existing tax declaration into an active server-side editor session."""

    def _run() -> dict[str, Any]:
        py = product_year_for_type(tax_type, tax_year)
        with session.build_client(mode="editor", product_year=py) as client:
            loaded = client.load_tax_declaration(
                declaration_id, password=password, product_year=py
            )
        session.set_active_declaration(
            {
                "id": declaration_id,
                "tax_year": tax_year,
                "tax_type": tax_type,
                "product_year": py,
                "sample": False,
            }
        )
        return {
            "loaded": loaded,
            "browser_url": f"{DEFAULT_BASE_URL}/web{py}/steuerfall/{declaration_id}",
        }

    return _guarded(_run)


@mcp.tool()
def save_declaration(close_session: bool = False) -> dict[str, Any]:
    """Persist the active declaration on the backend and optionally close the editor session."""

    def _run() -> dict[str, Any]:
        with session.build_client(mode="editor") as client:
            res = client.store_tax_declaration(close=close_session)
        if close_session:
            session.set_active_declaration(None)
        return {"saved": True, "closed": close_session, "result": res}

    return _guarded(_run)


@mcp.tool()
def close_declaration(
    declaration_id: int,
    tax_year: int = 2025,
    tax_type: str = "EST",
) -> dict[str, Any]:
    """Unlock/close a declaration that is marked open in another browser or device."""

    def _run() -> dict[str, Any]:
        py = product_year_for_type(tax_type, tax_year)
        with session.build_client(mode="management", product_year=py) as client:
            res = client.close_tax_declaration(declaration_id, product_year=py)
        return {"closed": True, "declaration_id": declaration_id, "result": res}

    return _guarded(_run)


@mcp.tool()
def migrate_previous_year(
    source_declaration_id: int,
    target_tax_year: int = 2025,
    target_tax_type: str = "EST",
    title: Optional[str] = None,
) -> dict[str, Any]:
    """Create a new declaration by migrating data from a previous-year declaration."""

    def _run() -> dict[str, Any]:
        py = product_year_for_type(target_tax_type, target_tax_year)
        with session.build_client(mode="management", product_year=py) as client:
            res = client.migrate_previous_year_tax_declaration(
                source_declaration_id,
                target_tax_year=target_tax_year,
                target_tax_type=target_tax_type,
                title=title,
            )
        return res if isinstance(res, dict) else {"result": res}

    return _guarded(_run)


@mcp.tool()
def start_sample_declaration(
    sample_type: str = "SINGLE",
    product_year: int = 2026,
) -> dict[str, Any]:
    """Open an anonymous WISO Musterfall sample declaration for safe exploration."""

    def _run() -> dict[str, Any]:
        with session.build_client(mode="editor", product_year=product_year) as client:
            res = client.start_sample_session(sample_type, product_year=product_year)
        session.set_active_declaration(
            {
                "id": None,
                "tax_year": product_year - 1,
                "tax_type": "EST",
                "product_year": product_year,
                "sample": True,
                "sample_type": sample_type,
            }
        )
        return res

    return _guarded(_run)


@mcp.tool()
def get_navigation(dialog_path: Optional[str] = None) -> dict[str, Any]:
    """Read the form navigation tree. Omit dialog_path for roots; pass e.g. 'AA' or 'NWFLSTB' to expand a section."""

    def _run() -> dict[str, Any]:
        with session.build_client(mode="editor") as client:
            raw = client.get_navigation(dialog_path=dialog_path)
        return parser.parse_navigation(raw)

    return _guarded(_run)


@mcp.tool()
def search_wiso(
    term: str,
    search_types: Optional[list[str]] = None,
    include_legal: bool = False,
    max_per_group: int = 10,
    include_info: bool = False,
) -> dict[str, Any]:
    """Search WISO Steuer Web's native index for dialogs, entered data, help, templates, and videos.

    When an editor session is active (``open_declaration`` or ``start_sample_declaration``),
    searches ``DIALOG`` (form masks including hidden/unused topics), ``CONTENT``
    (already-entered declaration values with ``dialog_path`` + ``control_name``),
    ``VIDEO``, ``TEMPLATES``, and ``HELP_ALL_ST``. Set ``include_legal=True`` to also
    search ``HELP_GES``, ``HELP_URT``, ``HELP_BFH``, and ``HELP_VERW``. Without an
    active editor session, runs in management mode (help/templates/videos only).
    """

    def _run() -> dict[str, Any]:
        mode = _gpt_mode()
        with session.build_client(mode=mode) as client:
            raw = client.search(
                term,
                search_types=search_types,
                include_legal=include_legal,
            )
        parsed = parser.parse_search_results(
            raw,
            max_per_group=(max_per_group if max_per_group > 0 else None),
            include_info=include_info,
        )
        parsed["term"] = term.strip()
        parsed["mode"] = mode
        requested_upper = (
            {t.strip().upper() for t in search_types if t and t.strip()}
            if search_types is not None
            else None
        )
        if mode != "editor" and (
            requested_upper is None
            or bool(requested_upper & {"DIALOG", "CONTENT"})
        ):
            parsed["note"] = (
                "No active editor session; DIALOG and CONTENT results require "
                "open_declaration or start_sample_declaration first."
            )
        return parsed

    return _guarded(_run)


@mcp.tool()
def get_search_keywords(term: str) -> dict[str, Any]:
    """Fetch WISO's official search keyword autocomplete suggestions for ``term``."""

    def _run() -> dict[str, Any]:
        with session.build_client(mode=_gpt_mode()) as client:
            keywords = client.get_search_keywords(term)
        return {
            "term": term.strip(),
            "count": len(keywords),
            "keywords": keywords,
        }

    return _guarded(_run)


@mcp.tool()
def get_dialog(
    dialog_path: str,
    include_display_only: bool = False,
) -> dict[str, Any]:
    """Fetch a tax dialog's fields, labels, current values, allowed ComboBox options, and plausis."""

    def _run() -> dict[str, Any]:
        with session.build_client(mode="editor") as client:
            raw = client.get_dialog(dialog_path)
        return parser.parse_dialog(raw, include_display_only=include_display_only)

    return _guarded(_run)


@mcp.tool()
def update_field(
    dialog_path: str,
    control_name: str,
    value: Any,
    dry_run: bool = True,
    allow_overwrite: bool = False,
) -> dict[str, Any]:
    """Preview or update a single control by technical ``control_name`` or German label.

    Defaults to ``dry_run=True`` (diff preview) and ``allow_overwrite=False``
    to protect VaSt / existing entries until explicitly confirmed.
    """

    def _run() -> dict[str, Any]:
        with session.build_client(mode="editor") as client:
            return guardrails.apply_guarded_fields(
                client,
                dialog_path,
                {control_name: value},
                dry_run=dry_run,
                allow_overwrite=allow_overwrite,
                single_mode=True,
            )

    return _guarded(_run)


@mcp.tool()
def fill_fields(
    dialog_path: str,
    fields: dict[str, Any],
    dry_run: bool = True,
    allow_overwrite: bool = False,
) -> dict[str, Any]:
    """Preview or batch-update multiple controls by technical ``control_name`` or German label.

    Defaults to ``dry_run=True`` (diff preview) and ``allow_overwrite=False``.
    Pauses and reports ``paused_for_post_edit`` if WISO prompts for a confirmation.
    """

    def _run() -> dict[str, Any]:
        if not fields:
            return {"ok": False, "error": "fields dict must not be empty"}
        with session.build_client(mode="editor") as client:
            return guardrails.apply_guarded_fields(
                client,
                dialog_path,
                fields,
                dry_run=dry_run,
                allow_overwrite=allow_overwrite,
                single_mode=False,
            )

    return _guarded(_run)


@mcp.tool()
def execute_action(
    dialog_path: str,
    control_name: str,
    action: Any,
    parameter: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Trigger an ActionButton/LinkButton or list/table action inside a dialog."""

    def _run() -> dict[str, Any]:
        with session.build_client(mode="editor") as client:
            raw = client.execute_action(
                control_name=control_name,
                action=action,
                dialog_path=dialog_path,
                parameter=parameter,
            )
        return parser.parse_update_result(raw)

    return _guarded(_run)


@mcp.tool()
def post_edit(
    dialog_path: str,
    control: str,
    user_answer: str = "YES",
) -> dict[str, Any]:
    """Confirm or dismiss a ``post_edit`` prompt returned by ``update_field``."""

    def _run() -> dict[str, Any]:
        with session.build_client(mode="editor") as client:
            raw = client.post_edit(
                control=control, dialog_path=dialog_path, user_answer=user_answer
            )
        return parser.parse_update_result(raw)

    return _guarded(_run)


@mcp.tool()
def check_dialog(
    target_dialog_path: Optional[str] = None,
    button_id: str = "ID_BTNOK",
) -> dict[str, Any]:
    """Commit/close the current dialog on the backend stack (optionally transitioning to target_dialog_path)."""

    def _run() -> dict[str, Any]:
        with session.build_client(mode="editor") as client:
            raw = client.check_dialog(target_dialog_path, button_id=button_id)
        return raw if isinstance(raw, dict) else {"result": raw}

    return _guarded(_run)


@mcp.tool()
def delete_table_rows(
    dialog_path: str,
    control_name: str,
    rows: list[int],
) -> dict[str, Any]:
    """Delete one or more row indices from a table control in the active dialog."""

    def _run() -> dict[str, Any]:
        with session.build_client(mode="editor") as client:
            raw = client.delete_table_rows(
                control_name=control_name, dialog_path=dialog_path, rows=rows
            )
        return parser.parse_update_result(raw)

    return _guarded(_run)


@mcp.tool()
def get_tax_value(tax_value_type: str = "END_BETRAG") -> dict[str, Any]:
    """Get the live calculated refund or payable amount (EUR) for the active declaration."""

    def _run() -> dict[str, Any]:
        with session.build_client(mode="editor") as client:
            raw = client.get_tax_value(tax_value_type=tax_value_type)
        return parser.parse_tax_value(raw)

    return _guarded(_run)


@mcp.tool()
def validate_declaration(validation_mode: str = "CHECK_AND_OPTIMIZE") -> dict[str, Any]:
    """Validate the declaration for errors, warnings, and optimization hints."""

    def _run() -> dict[str, Any]:
        with session.build_client(mode="editor") as client:
            raw = client.validate_all(validation_mode=validation_mode)
        return parser.parse_validation(raw)

    return _guarded(_run)


@mcp.tool()
def check_and_optimize() -> dict[str, Any]:
    """Run the full ``Prüfen und Optimieren`` view (errors/warnings, tips, unchecked migrated/VaSt dialogs)."""

    def _run() -> dict[str, Any]:
        with session.build_client(mode="editor") as client:
            return parser.run_check_and_optimize(client)

    return _guarded(_run)


@mcp.tool()
def generate_preview_pdf(
    output_path: Optional[str] = None,
    document_type: str = "VORSCHAU",
    for_partner: bool = False,
) -> dict[str, Any]:
    """Download a read-only draft preview PDF locally (never calls form-filing or ELSTER)."""

    def _run() -> dict[str, Any]:
        state = session.load_state()
        active = state.get("active_declaration") or {}
        decl_id = active.get("id") or "sample"
        dest = (
            Path(output_path).expanduser().resolve()
            if output_path
            else (Path.cwd() / f"wiso_preview_{decl_id}.pdf")
        )
        with session.build_client(mode="editor") as client:
            pdf_bytes = client.download_preview_pdf(
                document_type=document_type,
                for_partner=for_partner,
            )
        dest.write_bytes(pdf_bytes)
        return {
            "saved_pdf": str(dest),
            "bytes": len(pdf_bytes),
            "note": "Read-only draft preview; nothing was filed or submitted to ELSTER.",
        }

    return _guarded(_run)


@mcp.tool()
def browser_url(
    declaration_id: Optional[int] = None,
    tax_year: int = 2025,
    tax_type: str = "EST",
) -> dict[str, Any]:
    """Return the steuer-web.de URL where a human can review and submit the draft in a browser."""
    state = session.load_state()
    active = state.get("active_declaration") or {}
    did = declaration_id if declaration_id is not None else active.get("id")
    py = (
        active.get("product_year")
        if declaration_id is None and active.get("product_year")
        else product_year_for_type(tax_type, tax_year)
    )
    if did is None:
        return {"url": f"{DEFAULT_BASE_URL}/verwaltung"}
    return {
        "url": f"{DEFAULT_BASE_URL}/web{py}/steuerfall/{did}",
        "note": "Open in browser to review the prepared draft and submit manually.",
    }


@mcp.tool()
def get_ast_status(
    steuer_id: Optional[str] = None,
    api_year: Optional[int] = None,
) -> dict[str, Any]:
    """Check Steuer-Abruf (VaSt/AST) activation status."""

    def _run() -> dict[str, Any]:
        with session.build_client(mode="management") as client:
            res = client.get_ast_status(steuer_id=steuer_id, api_year=api_year)
        return res if isinstance(res, dict) else {"result": res}

    return _guarded(_run)


@mcp.tool()
def get_ast_records(
    tax_year: int = 2025,
    steuer_id: Optional[str] = None,
) -> dict[str, Any]:
    """List Steuer-Abruf (VaSt) certificates fetched by ELSTER (e.g. Lohnsteuerbescheinigungen)."""

    def _run() -> dict[str, Any]:
        with session.build_client(mode="management") as client:
            res = client.get_ast_records(tax_year=tax_year, steuer_id=steuer_id)
        return res if isinstance(res, dict) else {"records": res}

    return _guarded(_run)


@mcp.tool()
def list_elster_certificates() -> dict[str, Any]:
    """List uploaded ELSTER ``.pfx`` certificates with validity and stored-PIN metadata."""

    def _run() -> dict[str, Any]:
        with session.build_client(mode="management") as client:
            certs = parser.summarize_elster_certificates(client.get_elster_certificates())
        return {"certificates": certs}

    return _guarded(_run)


@mcp.tool()
def fetch_vast_with_certificate(
    certificate_id: Optional[int] = None,
    accept_changes: bool = False,
) -> dict[str, Any]:
    """Fetch VaSt / ELSTER records for the open declaration using an uploaded ELSTER certificate."""

    def _run() -> dict[str, Any]:
        with session.build_client(mode="editor") as client:
            return parser.run_vast_certificate_fetch(
                client,
                certificate_id=certificate_id,
                accept_changes=accept_changes,
            )

    return _guarded(_run)


@mcp.tool()
def list_steuerbox_items(
    tax_year: Optional[int] = None,
    only_tax_relevant: bool = False,
) -> dict[str, Any]:
    """List receipts and documents in WISO Steuer-Box."""

    def _run() -> dict[str, Any]:
        with session.build_client(mode="management") as client:
            res = client.get_steuer_box_items(
                tax_year=tax_year, only_tax_relevant=only_tax_relevant
            )
        return res if isinstance(res, dict) else {"items": res}

    return _guarded(_run)


@mcp.tool()
def upload_receipt(
    file_path: str,
    title: Optional[str] = None,
    tax_year: Optional[int] = 2025,
) -> dict[str, Any]:
    """Upload a local receipt/PDF to WISO DMS / Steuer-Box."""

    def _run() -> dict[str, Any]:
        with session.build_client(mode="management") as client:
            res = client.upload_dms_document(file_path, title=title, tax_year=tax_year)
        return res if isinstance(res, dict) else {"result": res}

    return _guarded(_run)


@mcp.tool()
def assign_receipts_to_dialog(item_refs: list[dict[str, Any]]) -> dict[str, Any]:
    """Assign Steuer-Box items to the active editor dialog via ``steuerBoxItemRefs``."""

    def _run() -> dict[str, Any]:
        with session.build_client(mode="editor") as client:
            res = client.assign_steuer_box_items_to_dialog(item_refs)
        return res if isinstance(res, dict) else {"result": res}

    return _guarded(_run)


def _gpt_mode() -> str:
    rs = session.load_state().get("rest_state") or {}
    return "editor" if rs.get("sessionId") else "management"


@mcp.tool()
def ask_steuer_gpt(
    question: str,
    chat_id: Optional[str] = None,
    dialog_path: Optional[str] = None,
    keep_chat: bool = True,
) -> dict[str, Any]:
    """Ask SteuerGPT (``/steuerKi``) a German tax or WISO-navigation question and return answer + citations."""

    def _run() -> dict[str, Any]:
        with session.build_client(mode=_gpt_mode()) as client:
            return parser.run_ask_steuer_gpt(
                client,
                question,
                chat_id=chat_id,
                dialog_path=dialog_path,
                keep_chat=keep_chat,
            )

    return _guarded(_run)


@mcp.tool()
def list_steuer_gpt_chats() -> dict[str, Any]:
    """List existing SteuerGPT chats in chronological order (newest first)."""

    def _run() -> dict[str, Any]:
        with session.build_client(mode="management") as client:
            chats = client.get_steuer_gpt_chats()
        return {"chats": chats}

    return _guarded(_run)


@mcp.tool()
def get_steuer_gpt_messages(chat_id: str) -> dict[str, Any]:
    """Read messages and citations from a SteuerGPT chat."""

    def _run() -> dict[str, Any]:
        with session.build_client(mode="management") as client:
            msgs = client.get_steuer_gpt_messages(chat_id)
        return {
            "chat_id": chat_id,
            "messages": [parser.parse_steuer_gpt_message(m) for m in msgs],
        }

    return _guarded(_run)


@mcp.tool()
def delete_steuer_gpt_chat(chat_id: str) -> dict[str, Any]:
    """Delete a SteuerGPT chat by ID."""

    def _run() -> dict[str, Any]:
        with session.build_client(mode="management") as client:
            res = client.delete_steuer_gpt_chat(chat_id)
        return {"deleted": True, "chat_id": chat_id, "result": res}

    return _guarded(_run)


@mcp.tool()
def search_steuer_gpt_dialogs(
    citation_context_paths: Optional[list[str]] = None,
    section_context_paths: Optional[list[str]] = None,
) -> dict[str, Any]:
    """Resolve SteuerGPT citation/section context paths into concrete WISO dialog paths."""

    def _run() -> dict[str, Any]:
        with session.build_client(mode=_gpt_mode()) as client:
            res = client.search_steuer_gpt_dialogs(
                citation_context_paths=citation_context_paths,
                section_context_paths=section_context_paths,
            )
        return res if isinstance(res, dict) else {"dialogs": res}

    return _guarded(_run)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
