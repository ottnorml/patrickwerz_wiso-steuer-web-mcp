"""Safety guardrails, label resolution, and diff preview for WISO Steuer Web."""

from __future__ import annotations

import re
from typing import Any, Optional

from . import parser

EMPTY_PLACEHOLDER_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"^\s*$"),
    re.compile(r"^tt\.mm\.jjjj$", re.IGNORECASE),
    re.compile(r"^[\s_.-]+$"),
    re.compile(r"^bitte\s+auswählen\.{0,3}$", re.IGNORECASE),
)


def _normalize_label(text: str) -> str:
    """Normalize a German UI label for case- and marker-insensitive matching."""
    cleaned = re.sub(r"\s+", " ", (text or "").strip())
    while cleaned.endswith(("*", ":")):
        cleaned = cleaned[:-1].strip()
    return cleaned.lower()


def _normalize_section_label_query(text: str) -> str:
    parts = [p.strip() for p in (text or "").split("/", 1)]
    if len(parts) == 2:
        return f"{_normalize_label(parts[0])} / {_normalize_label(parts[1])}"
    return _normalize_label(text)


def _to_float(value: Any) -> Optional[float]:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        s = value.strip()
        if not s:
            return None
        # Handle German decimals ("123,45") and plain floats ("123.45")
        if "," in s and "." not in s:
            s = s.replace(",", ".")
        elif "," in s and "." in s:
            # e.g. "1.234,56" -> "1234.56"
            s = s.replace(".", "").replace(",", ".")
        try:
            return float(s)
        except ValueError:
            return None
    return None


def is_effectively_empty(value: Any, *, state: Optional[str] = None) -> bool:
    """Return True if a WISO control value is blank, placeholder-only, or ES_EMPTY."""
    if state in ("ES_EMPTY", "EMPTY"):
        return True
    if value is None or value == []:
        return True
    if isinstance(value, dict):
        if "cells" in value and isinstance(value["cells"], list):
            return all(
                is_effectively_empty(c.get("text")) and is_effectively_empty(c.get("value"))
                for c in value["cells"]
                if isinstance(c, dict)
            )
        if "value" in value and "text" in value:
            return value["value"] in (None, "", -1) and is_effectively_empty(value["text"])
        return len(value) == 0
    if isinstance(value, str):
        s = value.strip()
        return any(p.match(s) for p in EMPTY_PLACEHOLDER_PATTERNS)
    return False


def _pick_from_matches(matches: list[dict[str, Any]], matched_by: str) -> dict[str, Any]:
    if len(matches) == 1:
        return {"status": "ok", "matched_by": matched_by, "control": matches[0]}
    enabled = [c for c in matches if not bool(c.get("disabled", False))]
    if len(enabled) == 1:
        return {"status": "ok", "matched_by": matched_by, "control": enabled[0]}
    return {
        "status": "ambiguous",
        "candidates": [
            {
                "control_name": c.get("control_name"),
                "label": c.get("label"),
                "section": c.get("section"),
                "disabled": bool(c.get("disabled", False)),
            }
            for c in matches
        ],
    }


def resolve_control(controls: list[dict[str, Any]], query: str) -> dict[str, Any]:
    """Resolve a control by exact/CI ``control_name``, German ``label``, or ``section / label``."""
    q = (query or "").strip()
    if not q:
        return {"status": "not_found"}

    exact = [c for c in controls if c.get("control_name") == q]
    if exact:
        return {"status": "ok", "matched_by": "control_name", "control": exact[0]}

    q_lower = q.lower()
    ci_name = [c for c in controls if str(c.get("control_name") or "").lower() == q_lower]
    if ci_name:
        return _pick_from_matches(ci_name, "control_name")

    nq = _normalize_label(q)
    label_matches = [
        c for c in controls if _normalize_label(str(c.get("label") or "")) == nq
    ]
    if label_matches:
        return _pick_from_matches(label_matches, "label")

    sec_query = _normalize_section_label_query(q)
    section_matches = [
        c
        for c in controls
        if f"{_normalize_label(str(c.get('section') or ''))} / {_normalize_label(str(c.get('label') or ''))}"
        == sec_query
    ]
    if section_matches:
        return _pick_from_matches(section_matches, "section_label")

    return {"status": "not_found"}


def prepare_wire_value(control: dict[str, Any], requested_value: Any) -> Any:
    """Coerce friendly strings into WISO wire payloads for AutoComplete and ComboBox controls."""
    if control.get("type") == "AutoCompleteStringEdit" and isinstance(requested_value, str):
        return {"cells": [{"value": requested_value, "text": requested_value}]}

    options = control.get("options")
    if options and isinstance(requested_value, str):
        req_norm = _normalize_label(requested_value)
        req_stripped = requested_value.strip()
        for opt in options:
            if not isinstance(opt, dict):
                continue
            opt_text = str(opt.get("text") or "")
            opt_val = opt.get("value")
            if _normalize_label(opt_text) == req_norm or (
                opt_val is not None and str(opt_val) == req_stripped
            ):
                return {"value": opt_val, "text": opt_text}

    return requested_value


def values_equal(old_value: Any, requested_value: Any, wire_value: Any) -> bool:
    """Compare existing parsed control value against requested and wire values."""
    if old_value == requested_value or old_value == wire_value:
        return True

    if isinstance(old_value, dict) and "value" in old_value and "text" in old_value:
        ov = old_value.get("value")
        ot = old_value.get("text")
        if isinstance(wire_value, dict) and wire_value.get("value") == ov:
            return True
        if ov is not None and str(ov) == str(requested_value).strip():
            return True
        if _normalize_label(str(ot or "")) == _normalize_label(str(requested_value or "")):
            return True

    f_old = _to_float(old_value)
    f_req = _to_float(requested_value)
    if f_old is not None and f_req is not None:
        return f_old == f_req

    if isinstance(old_value, str) and isinstance(requested_value, str):
        return old_value.strip() == requested_value.strip()

    return False


def build_fill_preview(
    parsed_dialog: dict[str, Any],
    requested_fields: dict[str, Any],
) -> dict[str, Any]:
    """Build a reviewable dry-run diff and overwrite check for a parsed dialog."""
    controls = parsed_dialog.get("controls") or []
    diffs: list[dict[str, Any]] = []
    missing_fields: list[str] = []
    ambiguous_fields: list[dict[str, Any]] = []
    disabled_fields: list[dict[str, Any]] = []
    overwrite_warnings: list[dict[str, Any]] = []

    for req_key, req_val in requested_fields.items():
        res = resolve_control(controls, req_key)
        status = res.get("status")
        if status == "not_found":
            missing_fields.append(req_key)
            continue
        if status == "ambiguous":
            ambiguous_fields.append(
                {
                    "requested_key": req_key,
                    "candidates": res.get("candidates", []),
                }
            )
            continue

        ctrl = res["control"]
        disabled = bool(ctrl.get("disabled", False))
        writable = not disabled
        cname = str(ctrl.get("control_name") or req_key)
        label = str(ctrl.get("label") or "")

        if disabled:
            disabled_fields.append(
                {
                    "requested_key": req_key,
                    "control_name": cname,
                    "label": label,
                }
            )

        old_val = ctrl.get("value")
        old_state = ctrl.get("state")
        wire_val = prepare_wire_value(ctrl, req_val)
        changed = not values_equal(old_val, req_val, wire_val)
        overwrites = writable and changed and not is_effectively_empty(old_val, state=old_state)

        diff = {
            "requested_key": req_key,
            "control_name": cname,
            "matched_by": res.get("matched_by"),
            "label": label,
            "section": ctrl.get("section") or "",
            "type": ctrl.get("type") or "",
            "old_value": old_val,
            "new_value": req_val,
            "wire_value": wire_val,
            "changed": changed,
            "overwrites_existing": overwrites,
            "disabled": disabled,
            "writable": writable,
        }
        diffs.append(diff)

        if overwrites:
            overwrite_warnings.append(
                {
                    "requested_key": req_key,
                    "control_name": cname,
                    "label": label,
                    "existing_value": old_val,
                    "new_value": req_val,
                }
            )

    return {
        "dialog_path": parsed_dialog.get("dialog_path"),
        "dialog_title": parsed_dialog.get("title"),
        "diffs": diffs,
        "missing_fields": missing_fields,
        "ambiguous_fields": ambiguous_fields,
        "disabled_fields": disabled_fields,
        "overwrite_warnings": overwrite_warnings,
        "has_overwrites": len(overwrite_warnings) > 0,
        "has_errors": bool(missing_fields or ambiguous_fields or disabled_fields),
    }


def apply_guarded_fields(
    client: Any,
    dialog_path: str,
    fields: dict[str, Any],
    *,
    dry_run: bool = True,
    allow_overwrite: bool = False,
    single_mode: bool = False,
) -> dict[str, Any]:
    """Inspect a dialog, build a guarded diff preview, and optionally apply writes."""
    if not fields:
        return {"ok": False, "error": "fields dict must not be empty"}

    parsed_dialog = parser.parse_dialog(client.get_dialog(dialog_path))
    preview = build_fill_preview(parsed_dialog, fields)

    if dry_run:
        return {
            "ok": not preview["has_errors"],
            "dry_run": True,
            "message": (
                "Dry run only — no values were written. Review the diff and "
                "call again with dry_run=False (or --apply) after confirmation."
            ),
            **preview,
        }

    if preview["has_errors"]:
        return {
            "ok": False,
            "dry_run": False,
            "error": "Field could not be resolved or is disabled.",
            **preview,
        }

    if preview["has_overwrites"] and not allow_overwrite:
        return {
            "ok": False,
            "dry_run": False,
            "error": (
                "Refusing to overwrite existing non-empty field without "
                "allow_overwrite=True (protects VaSt / prior entries)."
            ),
            **preview,
        }

    if single_mode:
        diff = preview["diffs"][0]
        if not diff["changed"]:
            return {
                "ok": True,
                "dry_run": False,
                "skipped": True,
                "message": "Field already has the requested value.",
                **preview,
            }
        raw = client.update_value(
            control_name=diff["control_name"],
            dialog_path=dialog_path,
            value=diff["wire_value"],
        )
        return {
            "ok": True,
            "dry_run": False,
            **preview,
            "result": parser.parse_update_result(raw),
        }

    pending = [d for d in preview["diffs"] if d["changed"] and d["writable"]]
    write_results: list[dict[str, Any]] = []
    for idx, diff in enumerate(pending):
        raw = client.update_value(
            control_name=diff["control_name"],
            dialog_path=dialog_path,
            value=diff["wire_value"],
        )
        parsed_res = parser.parse_update_result(raw)
        write_results.append(
            {
                "control_name": diff["control_name"],
                "label": diff["label"],
                **parsed_res,
            }
        )
        if parsed_res.get("post_edit"):
            return {
                "ok": True,
                "dry_run": False,
                **preview,
                "write_results": write_results,
                "paused_for_post_edit": parsed_res["post_edit"],
                "remaining_fields": [d["requested_key"] for d in pending[idx + 1 :]],
            }

    return {
        "ok": True,
        "dry_run": False,
        **preview,
        "write_results": write_results,
    }
