"""Parsers transforming WISO Steuer Web's verbose UI JSON into agent-ready structures."""

from __future__ import annotations

import html
import re
import time
from datetime import datetime, timezone
from typing import Any, Optional

from .client import AuthExpiredError, WisoError

_DISPLAY_ONLY_CONTROLS = {"StaticText", "InfoBox", "Image"}


def _clean_text(value: Optional[str]) -> str:
    if not value:
        return ""
    text = html.unescape(str(value)).replace("\xa0", " ")
    text = re.sub(r"<[^>]+>", "", text)
    return re.sub(r"\s+", " ", text).strip()


def _flatten_sections(sections: Any, parts: list[str]) -> None:
    for sec in sections or []:
        if not isinstance(sec, dict):
            continue
        if sec.get("headline"):
            parts.append(_clean_text(sec["headline"]))
        for child in sec.get("children") or []:
            if not isinstance(child, dict):
                continue
            val = child.get("value")
            if isinstance(val, dict):
                _flatten_sections(val.get("sections"), parts)
            elif val:
                parts.append(_clean_text(val))
            if child.get("sections"):
                _flatten_sections(child.get("sections"), parts)
            for item in child.get("items") or []:
                if not isinstance(item, dict):
                    continue
                txt = (item.get("text") or {}).get("value")
                if isinstance(txt, dict):
                    _flatten_sections(txt.get("sections"), parts)
                elif txt:
                    parts.append(f"- {_clean_text(txt)}")


def extract_text_block(tb: Optional[dict[str, Any]]) -> str:
    """Flatten a WISO ``textBlock`` object into concise plain text."""
    if not isinstance(tb, dict):
        return ""
    parts: list[str] = []
    if tb.get("headline"):
        parts.append(_clean_text(tb["headline"]))

    for block_key in ("teaser", "details"):
        section_container = tb.get(block_key)
        if isinstance(section_container, dict):
            _flatten_sections(section_container.get("sections"), parts)

    if tb.get("instructions"):
        parts.append(_clean_text(tb["instructions"]))
    return "\n".join(p for p in parts if p)


def parse_navigation(node: dict[str, Any]) -> dict[str, Any]:
    """Summarize a navigation tree node recursively."""
    if not isinstance(node, dict):
        return {}
    children = [parse_navigation(c) for c in (node.get("children") or [])]
    return {
        "title": _clean_text(node.get("title")),
        "dialog_path": node.get("dialogPath"),
        "target_type": node.get("targetType"),
        "editing_state": node.get("editingState"),
        "has_data": node.get("hasData"),
        "has_children": node.get("hasChildren"),
        "children_loaded": node.get("childrenLoaded"),
        "children": children,
    }


def _extract_control_value(ctrl: dict[str, Any]) -> tuple[Any, Optional[str]]:
    raw_val = ctrl.get("value")
    if not isinstance(raw_val, dict):
        return raw_val, None
    state = raw_val.get("state")
    if "rows" in raw_val and isinstance(raw_val["rows"], list):
        rows_out = []
        for row in raw_val["rows"]:
            if not isinstance(row, dict):
                continue
            rows_out.append(
                {
                    "cols": [_clean_text(str(c)) for c in (row.get("cols") or [])],
                    "row_dialog_path": row.get("rowDialogPath"),
                    "editing_state": row.get("editingState"),
                }
            )
        return rows_out, state
    data = raw_val.get("data")
    if isinstance(data, dict):
        if "cells" in data and isinstance(data["cells"], list):
            texts = [c.get("text") or c.get("value") for c in data["cells"] if isinstance(c, dict)]
            return texts[0] if len(texts) == 1 else texts, state
        if "value" in data and "text" in data:
            return {"value": data["value"], "text": _clean_text(str(data["text"]))}, state
    return data, state


def _extract_control_options(ctrl: dict[str, Any]) -> Optional[list[dict[str, Any]]]:
    content = ctrl.get("content")
    if not isinstance(content, dict):
        return None
    table = content.get("dataTableLink")
    if not isinstance(table, dict):
        return None
    rows = table.get("rows") or []
    options: list[dict[str, Any]] = []
    for row in rows:
        cells = row.get("cells") or []
        if not cells:
            continue
        first = cells[0]
        if isinstance(first, dict):
            options.append(
                {
                    "value": first.get("value"),
                    "text": _clean_text(str(first.get("text") or "")),
                }
            )
    return options or None


def _extract_plausis(plausis: Any) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for p in plausis or []:
        if not isinstance(p, dict):
            continue
        tb = p.get("textBlock")
        out.append(
            {
                "name": p.get("name"),
                "type": p.get("type"),
                "control_name": p.get("controlName"),
                "context_path": p.get("contextPath"),
                "message": extract_text_block(tb) if tb else _clean_text(p.get("text")),
            }
        )
    return out


def _flatten_paragraphs(paragraphs: Any, *, include_display_only: bool = False) -> list[dict[str, Any]]:
    controls_out: list[dict[str, Any]] = []
    for para in paragraphs or []:
        section_title = _clean_text(para.get("title"))
        for br in para.get("blockRows") or []:
            row_controls: list[dict[str, Any]] = []
            for block in br.get("blocks") or []:
                for cell in block.get("cells") or []:
                    for ctrl in cell.get("controls") or []:
                        if isinstance(ctrl, dict):
                            row_controls.append(ctrl)

            row_labels = [
                _clean_text(c.get("text"))
                for c in row_controls
                if c.get("type") == "StaticText" and c.get("text")
            ]
            row_label = " / ".join(dict.fromkeys(lbl for lbl in row_labels if lbl))

            for ctrl in row_controls:
                ctype = ctrl.get("type")
                if ctype in _DISPLAY_ONLY_CONTROLS and not include_display_only:
                    continue
                appearance = ctrl.get("appearance") or {}
                value, val_state = _extract_control_value(ctrl)
                explicit_label = _clean_text(ctrl.get("label")) or _clean_text(
                    ctrl.get("alternateLabel")
                )
                label = explicit_label or row_label
                entry: dict[str, Any] = {
                    "control_name": ctrl.get("name"),
                    "type": ctype,
                    "section": section_title,
                    "label": label,
                    "value": value,
                    "state": val_state,
                    "disabled": bool(appearance.get("disable", False)),
                    "required": bool(appearance.get("necessarySymbol", False)),
                }
                if ctype == "StaticText":
                    entry["text"] = _clean_text(ctrl.get("text"))
                options = _extract_control_options(ctrl)
                if options is not None:
                    entry["options"] = options
                if ctype == "ListBox":
                    cols = [
                        _clean_text(c.get("title"))
                        for c in (ctrl.get("cols") or [])
                        if isinstance(c, dict)
                    ]
                    if cols:
                        entry["columns"] = cols
                    action_btns = (
                        (appearance.get("actionButtonList") or {}).get("actionButtons") or []
                    )
                    if action_btns:
                        entry["action_buttons"] = [
                            {
                                "control_name": b.get("name"),
                                "label": _clean_text(b.get("label")),
                                "action": (b.get("appearance") or {}).get("action"),
                            }
                            for b in action_btns
                            if isinstance(b, dict)
                        ]
                tooltip = appearance.get("tooltip")
                if isinstance(tooltip, dict) and tooltip.get("textBlock"):
                    entry["tooltip"] = extract_text_block(tooltip["textBlock"])
                plausis = _extract_plausis(ctrl.get("plausis"))
                if plausis:
                    entry["plausis"] = plausis
                controls_out.append(entry)
    return controls_out


def parse_dialog(raw: dict[str, Any], *, include_display_only: bool = False) -> dict[str, Any]:
    """Flatten a ``getDialog`` payload into agent-friendly sections & controls."""
    if not isinstance(raw, dict):
        return {"raw": raw}
    layout = raw.get("layout") or {}
    controls = _flatten_paragraphs(
        layout.get("paragraphs"), include_display_only=include_display_only
    )
    buttons = [
        {
            "id": b.get("btnId"),
            "text": _clean_text(b.get("text")),
            "visible": b.get("visible"),
            "enabled": b.get("enabled"),
        }
        for b in (raw.get("buttonConfiguration") or [])
        if isinstance(b, dict)
    ]
    return {
        "dialog_path": raw.get("dialogPath") or raw.get("contextPath"),
        "level0_dialog_path": raw.get("level0DialogPath"),
        "title": _clean_text(raw.get("title")),
        "subtitle": _clean_text(raw.get("subtitle")),
        "state": raw.get("state"),
        "complete": raw.get("complete"),
        "has_data": raw.get("hasData"),
        "tax_amount": raw.get("taxAmount"),
        "controls": controls,
        "dialog_plausis": _extract_plausis(raw.get("dialogPlausis")),
        "buttons": buttons,
        "post_edit": raw.get("postEdit"),
        "breadcrumb": [
            {
                "name": _clean_text(b.get("breadcrumbItemName")),
                "dialog_path": b.get("breadcrumbItemDialogPath"),
            }
            for b in (raw.get("breadcrumb") or [])
            if isinstance(b, dict)
        ],
    }


def parse_update_result(raw: dict[str, Any]) -> dict[str, Any]:
    """Extract changed controls, plausis, and flags from ``updateValue``/``executeAction``."""
    if not isinstance(raw, dict):
        return {"raw": raw}
    layout = raw.get("layout") or {}
    changed_controls = _flatten_paragraphs(layout.get("paragraphs"))
    return {
        "context_path": raw.get("contextPath"),
        "state": raw.get("state"),
        "complete": raw.get("complete"),
        "tax_amount": raw.get("taxAmount"),
        "force_update_navigation": bool(raw.get("forceUpdateNavigation", False)),
        "force_calculate_tax_value": bool(raw.get("forceCalculateTaxValue", False)),
        "changed_controls": changed_controls,
        "dialog_plausis": _extract_plausis(raw.get("dialogPlausis")),
        "post_edit": raw.get("postEdit"),
    }


def parse_tax_value(raw: dict[str, Any]) -> dict[str, Any]:
    """Summarize ``getTaxValue`` response."""
    if not isinstance(raw, dict):
        return {"raw": raw}
    return {
        "tax_amount": raw.get("taxAmount"),
        "taxpayer": raw.get("steuerpflichtiger"),
        "partner": raw.get("partner"),
        "currency": "EUR",
    }


def parse_validation(raw: dict[str, Any]) -> dict[str, Any]:
    """Summarize ``validateAll`` plausibility/ELSTER findings."""
    if not isinstance(raw, dict):
        return {"raw": raw}
    items: list[dict[str, Any]] = []
    for entry in raw.get("validationResults") or []:
        if not isinstance(entry, dict):
            continue
        res = entry.get("result") or {}
        destinations = [
            {
                "dialog_path": d.get("dlg"),
                "context_path": d.get("db"),
                "dialog_title": _clean_text(d.get("dialogTitle")),
            }
            for d in (res.get("destinations") or [])
            if isinstance(d, dict)
        ]
        items.append(
            {
                "source": entry.get("source"),
                "control_name": entry.get("controlName"),
                "dialog_path": (
                    entry.get("dialogPath")
                    or res.get("dialogPath")
                    or (destinations[0]["dialog_path"] if destinations else None)
                ),
                "type": res.get("type") or entry.get("type"),
                "name": res.get("name"),
                "ignored": bool(res.get("ignored", False)),
                "message": extract_text_block(res.get("textBlock")),
                "destinations": destinations,
                "owner": (res.get("ownerInfo") or {}).get("owner"),
            }
        )
    return {
        "has_blocking_error": bool(raw.get("hasBlockingError", False)),
        "count": len(items),
        "items": items,
    }


def _map_state_dialogs(entries: Optional[list[dict[str, Any]]]) -> list[dict[str, Any]]:
    return [
        {
            "dialog_path": d.get("dialogPath"),
            "dialog_title": _clean_text(d.get("dialogTitle")),
            "context_path": d.get("contextPath"),
        }
        for d in (entries or [])
        if isinstance(d, dict)
    ]


def parse_check_and_optimize(
    validation_raw: dict[str, Any],
    *,
    generated_dialogs: Optional[list[dict[str, Any]]] = None,
    vast_dialogs: Optional[list[dict[str, Any]]] = None,
    deep_links: Optional[dict[str, Any]] = None,
    steuerbox_items: Any = None,
) -> dict[str, Any]:
    """Combine validation, unchecked migrated/VaSt dialogs, deep links, and Steuer-Box items."""
    parsed_val = parse_validation(validation_raw)
    error_types = {"error", "critical_error", "warning"}
    errors_and_warnings: list[dict[str, Any]] = []
    tips_and_hints: list[dict[str, Any]] = []
    ignored: list[dict[str, Any]] = []

    for item in parsed_val.get("items") or []:
        if item.get("ignored"):
            ignored.append(item)
        elif str(item.get("type") or "").lower() in error_types:
            errors_and_warnings.append(item)
        else:
            tips_and_hints.append(item)

    unchecked_migrated = _map_state_dialogs(generated_dialogs)
    unchecked_vast = _map_state_dialogs(vast_dialogs)

    links: list[dict[str, Any]] = []
    for opt in ((deep_links or {}).get("options") or []):
        if not isinstance(opt, dict):
            continue
        for lnk in opt.get("links") or []:
            if isinstance(lnk, dict):
                links.append(
                    {
                        "identifier": lnk.get("identifier"),
                        "label": _clean_text(lnk.get("label") or lnk.get("title")),
                        "dialog_path": lnk.get("dialogPath"),
                    }
                )

    unassigned_count = 0
    if isinstance(steuerbox_items, list):
        unassigned_count = len(steuerbox_items)
    elif isinstance(steuerbox_items, dict):
        items_list = (
            steuerbox_items.get("items")
            or steuerbox_items.get("steuerBoxItems")
            or []
        )
        if isinstance(items_list, list):
            unassigned_count = len(items_list)

    return {
        "has_blocking_error": parsed_val["has_blocking_error"],
        "counts": {
            "errors_and_warnings": len(errors_and_warnings),
            "tips_and_hints": len(tips_and_hints),
            "ignored": len(ignored),
            "unchecked_migrated_dialogs": len(unchecked_migrated),
            "unchecked_vast_dialogs": len(unchecked_vast),
            "unassigned_steuerbox_items": unassigned_count,
        },
        "errors_and_warnings": errors_and_warnings,
        "tips_and_hints": tips_and_hints,
        "ignored": ignored,
        "unchecked_migrated_dialogs": unchecked_migrated,
        "unchecked_vast_dialogs": unchecked_vast,
        "deep_link_options": links,
    }


def run_check_and_optimize(client: Any) -> dict[str, Any]:
    """Fetch and parse all ``Prüfen und Optimieren`` signals from the active editor."""
    val_raw = client.validate_all("CHECK_AND_OPTIMIZE")
    gen = client.get_dialogs_by_state("ES_GENERATED")
    vast = client.get_dialogs_by_state("ES_VAST")
    deep = client.get_deep_link_options("CHECK_AND_OPTIMIZE")
    try:
        sb = client.get_steuer_box_items()
    except Exception:
        sb = None
    return parse_check_and_optimize(
        val_raw,
        generated_dialogs=gen,
        vast_dialogs=vast,
        deep_links=deep,
        steuerbox_items=sb,
    )


def parse_overview_info(raw: dict[str, Any]) -> dict[str, Any]:
    """Summarize ``getOverviewInfo`` dialog lists."""
    if not isinstance(raw, dict):
        return {"raw": raw}

    def _map_dialogs(entries: Any) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for d in entries or []:
            if isinstance(d, dict):
                out.append(
                    {
                        "title": _clean_text(d.get("title") or d.get("name")),
                        "dialog_path": d.get("dialogPath"),
                        "editing_state": d.get("editingState"),
                        "has_data": d.get("hasData"),
                    }
                )
        return out

    return {
        "dialogs_in_use": _map_dialogs(raw.get("dialogsInUse")),
        "dialogs_unused": _map_dialogs(raw.get("dialogsUnused")),
        "next_dialog": (raw.get("nextServiceDialog") or {}).get("dialogPath"),
        "previous_dialog": (raw.get("previousServiceDialog") or {}).get("dialogPath"),
    }


def summarize_elster_certificates(raw_certs: Any) -> list[dict[str, Any]]:
    """Return sanitized ELSTER certificate metadata without PEM key blobs."""
    items = raw_certs if isinstance(raw_certs, list) else []
    now_ms = int(time.time() * 1000)
    out: list[dict[str, Any]] = []
    for c in items:
        if not isinstance(c, dict):
            continue
        exp_ms = c.get("expirationDate")
        expires_utc = (
            datetime.fromtimestamp(exp_ms / 1000, tz=timezone.utc).isoformat()
            if exp_ms
            else None
        )
        out.append(
            {
                "id": c.get("id"),
                "name": c.get("name"),
                "expires_utc": expires_utc,
                "expired": bool(exp_ms is not None and exp_ms <= now_ms),
                "pin_stored": bool(c.get("pinStored", False)),
            }
        )
    return out


def run_vast_certificate_fetch(
    client: Any,
    *,
    certificate_id: Optional[int] = None,
    accept_changes: bool = False,
) -> dict[str, Any]:
    """Run ELSTER VaSt certificate retrieval and cleanly close the VaSt wizard."""
    certs = summarize_elster_certificates(client.get_elster_certificates())
    if certificate_id is None:
        valid = [c for c in certs if not c["expired"] and c["pin_stored"]]
        if len(valid) != 1:
            raise WisoError(
                f"Expected exactly 1 valid ELSTER certificate with stored PIN, found {len(valid)}. Pass certificate_id explicitly."
            )
        cid = int(valid[0]["id"])
    else:
        cid = int(certificate_id)

    start_res = client.start_vast_assistent(
        ast_steuer_ids=[],
        certificate_requests=[{"certificateId": cid, "certificatePin": ""}],
        test_mode=False,
    )
    active = bool((start_res.get("vaStAssistentStartResult") or {}).get("active"))
    records: Any = None
    if active:
        try:
            records = client.get_vast_records(record_type="ALLE", previous_tax_year=False)
        finally:
            client.end_vast_assistent(accept_changes=accept_changes)

    return {
        "certificate_id": cid,
        "start_result": start_res,
        "records": records,
        "accepted": accept_changes,
    }


def parse_steuer_gpt_message(raw: Any) -> dict[str, Any]:
    """Summarize a SteuerGPT chat message and extract structured citations."""
    if not isinstance(raw, dict):
        return {"raw": raw}

    citations: list[dict[str, Any]] = []
    raw_cites = raw.get("citations") or raw.get("sources") or []
    if isinstance(raw_cites, list):
        for c in raw_cites:
            if not isinstance(c, dict):
                continue
            meta = c.get("meta") if isinstance(c.get("meta"), dict) else {}
            pub = meta.get("publication") if isinstance(meta.get("publication"), dict) else {}
            citations.append(
                {
                    "title": _clean_text(c.get("title") or pub.get("title") or meta.get("title")),
                    "document_type": c.get("document_type") or pub.get("document_type"),
                    "context_path": c.get("contextPath") or c.get("context_path") or meta.get("contextPath"),
                    "section_context_path": (
                        c.get("sectionContextPath")
                        or c.get("section_context_path")
                        or meta.get("sectionContextPath")
                    ),
                    "url": c.get("url") or pub.get("url"),
                }
            )

    return {
        "id": raw.get("id"),
        "role": raw.get("role"),
        "content": raw.get("content") or "",
        "created_at": raw.get("created_at") or raw.get("createdAt"),
        "citations": citations,
    }


def run_ask_steuer_gpt(
    client: Any,
    question: str,
    *,
    chat_id: Optional[str] = None,
    dialog_path: Optional[str] = None,
    keep_chat: bool = True,
) -> dict[str, Any]:
    """Create (or continue) a SteuerGPT chat, stream the answer, and optionally clean up."""
    if chat_id is None:
        try:
            meta = client.get_steuer_gpt_chat_params(dialog_path=dialog_path)
        except AuthExpiredError:
            raise
        except Exception:
            meta = None
        created = client.create_steuer_gpt_chat(question[:255], meta=meta)
        cid = str(created.get("id") or "")
        if not cid:
            raise WisoError("create_steuer_gpt_chat did not return a chat id.")
        created_new = True
    else:
        cid = str(chat_id)
        created_new = False

    try:
        streamed = client.send_steuer_gpt_message(cid, question)
        final_raw: Any = None
        final_msg: dict[str, Any] = {}
        msg_id = streamed.get("message_id")
        if msg_id:
            try:
                final_raw = client.get_steuer_gpt_message(cid, str(msg_id))
                final_msg = parse_steuer_gpt_message(final_raw)
            except Exception:
                final_raw = None

        return {
            "chat_id": cid,
            "kept_chat": (not created_new) or keep_chat,
            "message_id": msg_id,
            "answer": final_msg.get("content") or streamed.get("content") or "",
            "citations": final_msg.get("citations", []),
            "waiting_messages": streamed.get("waiting_messages", []),
            "errors": streamed.get("errors", []),
            "raw_message": final_raw if final_raw else None,
        }
    finally:
        if created_new and not keep_chat:
            try:
                client.delete_steuer_gpt_chat(cid)
            except Exception:
                pass


_SEARCH_TYPE_LABELS: dict[str, str] = {
    "DIALOG": "Eingabemasken",
    "CONTENT": "Daten",
    "HELP_ALL_ST": "Hilfe",
    "HELP_GES": "Gesetze",
    "HELP_URT": "Urteile",
    "HELP_BFH": "Laufende Verfahren",
    "HELP_VERW": "Verwaltungsanweisungen",
    "HELP_EST": "Einkommensteuer",
    "HELP_UST": "Umsatzsteuer",
    "HELP_GST": "Gewerbesteuer",
    "HELP_TEST": "Test",
    "HELP_ALL_LAW": "Recht",
    "TEMPLATES": "Musterschreiben",
    "VIDEO": "Videos",
}

_HELP_SEARCH_TYPES: frozenset[str] = frozenset(
    {
        "HELP_ALL_ST",
        "HELP_GST",
        "HELP_EST",
        "HELP_UST",
        "HELP_GES",
        "HELP_URT",
        "HELP_BFH",
        "HELP_VERW",
        "HELP_TEST",
        "HELP_ALL_LAW",
    }
)


def _parse_search_entry(
    entry: dict[str, Any],
    group_type: str,
    base_url: Optional[str],
    *,
    include_info: bool = False,
) -> dict[str, Any]:
    """Normalize a single entry returned by ``/search/search``."""
    out: dict[str, Any] = {"title": _clean_text(entry.get("title"))}
    breadcrumb = [_clean_text(b) for b in (entry.get("breadcrumb") or []) if b]
    if breadcrumb:
        out["breadcrumb"] = breadcrumb

    target = entry.get("target")
    if group_type in ("DIALOG", "CONTENT"):
        if isinstance(target, str) and target:
            if "#" in target:
                dlg_path, ctrl_name = target.split("#", 1)
                out["dialog_path"] = dlg_path
                out["control_name"] = ctrl_name
            else:
                out["dialog_path"] = target
        else:
            out["dialog_path"] = None

        if entry.get("editingState"):
            out["editing_state"] = entry["editingState"]

        sub_entries = [
            _parse_search_entry(sub, group_type, base_url, include_info=include_info)
            for sub in (entry.get("entries") or [])
            if isinstance(sub, dict)
        ]
        if sub_entries:
            out["entries"] = sub_entries
    elif group_type in _HELP_SEARCH_TYPES or group_type == "TEMPLATES":
        url = f"{base_url}{target}" if (base_url and target) else target
        if url:
            out["url"] = url
    elif group_type == "VIDEO":
        url = f"{base_url}video/{target}" if (base_url and target) else target
        if url:
            out["url"] = url
        if entry.get("videoId") is not None:
            out["video_id"] = entry["videoId"]
        if entry.get("youTubeId"):
            out["youtube_id"] = entry["youTubeId"]
    elif target is not None:
        out["target"] = target

    if include_info:
        info_text = _clean_text(entry.get("info")) or extract_text_block(
            entry.get("textBlock")
        )
        if info_text:
            out["info"] = info_text

    return out


def parse_search_results(
    raw: Any,
    *,
    max_per_group: Optional[int] = 10,
    include_info: bool = False,
) -> dict[str, Any]:
    """Transform WISO ``/search/search`` groups into compact agent-ready results."""
    if not isinstance(raw, list):
        return {"total_count": 0, "counts": {}, "groups": []}

    counts: dict[str, int] = {}
    groups: list[dict[str, Any]] = []
    total_count = 0

    for group in raw:
        if not isinstance(group, dict):
            continue
        gtype = str(group.get("type") or "UNKNOWN")
        raw_entries = [e for e in (group.get("entries") or []) if isinstance(e, dict)]
        total = len(raw_entries)
        counts[gtype] = total
        total_count += total
        if total == 0:
            continue

        base_url = (
            group.get("helpURL")
            or group.get("templatesURL")
            or group.get("videoURL")
        )
        sliced = (
            raw_entries[:max_per_group]
            if max_per_group is not None and max_per_group > 0
            else raw_entries
        )
        groups.append(
            {
                "type": gtype,
                "label": _SEARCH_TYPE_LABELS.get(gtype, gtype),
                "total": total,
                "truncated": len(sliced) < total,
                "entries": [
                    _parse_search_entry(
                        e, gtype, base_url, include_info=include_info
                    )
                    for e in sliced
                ],
            }
        )

    return {
        "total_count": total_count,
        "counts": counts,
        "groups": groups,
    }
