"""Hybrid Playwright + REST session management for WISO Steuer Web.

Login uses a dedicated persistent Playwright Chromium profile so the user can
complete Buhl Account SSO and 2FA in a visible browser window. Once logged in,
the ``restState`` (``buhlTicket``, ``userGlobalId``, ``sessionId``) and sticky
cookies are extracted from ``sessionStorage["AkitaStores"]`` and persisted to
``.session/state.json`` (mode ``0600``) for direct ``httpx`` API replay.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from .client import (
    AuthExpiredError,
    DEFAULT_BASE_URL,
    RestState,
    WisoClient,
    WisoError,
)

def _default_session_root() -> Path:
    env_dir = os.environ.get("WISO_SESSION_DIR")
    if env_dir:
        return Path(env_dir).expanduser()
    repo_session = Path(__file__).resolve().parent.parent.parent / ".session"
    if repo_session.is_dir():
        return repo_session
    return Path.home() / ".config" / "wiso-steuer-mcp"


SESSION_ROOT = _default_session_root()

_LOGIN_LOCK = threading.Lock()
_LAST_LOGIN_SPAWN = 0.0
_LOGIN_COOLDOWN_S = 10.0


def _ensure_private_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        os.chmod(path, 0o700)
    except OSError:
        pass
    return path


def _state_path() -> Path:
    _ensure_private_dir(SESSION_ROOT)
    return SESSION_ROOT / "state.json"


def _browser_profile_dir() -> Path:
    return _ensure_private_dir(SESSION_ROOT / "browser")


def _login_lock_path() -> Path:
    _ensure_private_dir(SESSION_ROOT)
    return SESSION_ROOT / "login.lock"


def _write_secure_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)


def load_state() -> dict[str, Any]:
    path = _state_path()
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_state(
    *,
    rest_state: RestState,
    cookies: list[dict[str, Any]],
    active_declaration: Optional[dict[str, Any]] = None,
    user_agent: Optional[str] = None,
    app_secrets: Optional[dict[str, str]] = None,
) -> None:
    existing = load_state()
    if active_declaration is None:
        active_declaration = existing.get("active_declaration")
    if user_agent is None:
        user_agent = existing.get("user_agent")
    merged_secrets = dict(existing.get("app_secrets") or {})
    if app_secrets:
        merged_secrets.update(app_secrets)
    payload = {
        "rest_state": rest_state.to_dict(),
        "cookies": cookies,
        "active_declaration": active_declaration,
        "user_agent": user_agent,
        "app_secrets": merged_secrets,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    _write_secure_json(_state_path(), payload)


def set_active_declaration(declaration: Optional[dict[str, Any]]) -> None:
    state = load_state()
    state["active_declaration"] = declaration
    state["updated_at"] = datetime.now(timezone.utc).isoformat()
    _write_secure_json(_state_path(), state)


def clear_state() -> None:
    path = _state_path()
    if path.exists():
        path.unlink()


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def is_login_in_progress() -> bool:
    lp = _login_lock_path()
    if not lp.exists():
        return False
    try:
        info = json.loads(lp.read_text(encoding="utf-8"))
        pid = int(info.get("pid", 0))
        started = float(info.get("started_at", 0))
        if _pid_alive(pid) and (time.time() - started) < 360:
            return True
    except Exception:
        pass
    try:
        lp.unlink()
    except OSError:
        pass
    return False


def _require_playwright():
    try:
        from playwright.sync_api import sync_playwright

        return sync_playwright
    except ImportError as exc:
        raise WisoError(
            "Playwright is not installed. Run `uv pip install playwright` in the wiso-steuer-mcp venv."
        ) from exc


def login(timeout_s: int = 300) -> dict[str, Any]:
    """Open a real Chromium window for Buhl SSO + 2FA and capture ``restState``."""
    sync_playwright = _require_playwright()
    lock_path = _login_lock_path()
    _write_secure_json(lock_path, {"pid": os.getpid(), "started_at": time.time()})

    try:
        with sync_playwright() as p:
            ctx = p.chromium.launch_persistent_context(
                user_data_dir=str(_browser_profile_dir()),
                headless=False,
                channel="chromium",
            )
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            page.goto(f"{DEFAULT_BASE_URL}/verwaltung", wait_until="domcontentloaded")

            deadline = time.time() + timeout_s
            captured_rs: Optional[dict[str, Any]] = None
            while time.time() < deadline:
                try:
                    raw_akita = page.evaluate(
                        "() => sessionStorage.getItem('AkitaStores')"
                    )
                    if raw_akita:
                        akita = json.loads(raw_akita)
                        rs = akita.get("restState") or {}
                        if rs.get("buhlTicket") and rs.get("userGlobalId"):
                            captured_rs = rs
                            break
                except Exception:
                    # Page may be mid-navigation across buhl.de SSO redirects.
                    pass
                page.wait_for_timeout(1000)

            if not captured_rs:
                ctx.close()
                raise AuthExpiredError(
                    f"Timed out after {timeout_s}s waiting for Buhl SSO login to complete.",
                    status_code=401,
                )

            user_agent: Optional[str] = None
            try:
                user_agent = page.evaluate("() => navigator.userAgent")
            except Exception:
                user_agent = None
            cookies = ctx.cookies()
            ctx.close()

        rs_obj = RestState.from_dict(captured_rs)
        save_state(rest_state=rs_obj, cookies=cookies, user_agent=user_agent)
        uid = rs_obj.user_global_id or ""
        return {
            "logged_in": True,
            "user_global_id_prefix": f"{uid[:8]}..." if uid else None,
            "has_session_id": rs_obj.has_editor_session,
            "user_agent": user_agent,
        }
    finally:
        try:
            lock_path.unlink()
        except OSError:
            pass


def start_login(timeout_s: int = 300) -> dict[str, Any]:
    """Spawn interactive Playwright login in a background process (non-blocking)."""
    global _LAST_LOGIN_SPAWN
    with _LOGIN_LOCK:
        if is_login_in_progress():
            return {
                "status": "login_in_progress",
                "message": "A Buhl login browser window is already open. Complete login + 2FA there, then call `session_status`.",
            }
        now = time.time()
        if now - _LAST_LOGIN_SPAWN < _LOGIN_COOLDOWN_S:
            return {
                "status": "cooldown",
                "message": "Login was just triggered; wait a few seconds and check `session_status`.",
            }
        _LAST_LOGIN_SPAWN = now

        src_dir = str(Path(__file__).resolve().parent.parent)
        env = dict(os.environ)
        existing_pp = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = f"{src_dir}:{existing_pp}" if existing_pp else src_dir

        subprocess.Popen(
            [
                sys.executable,
                "-m",
                "wiso_steuer_mcp.cli",
                "login",
                "--timeout",
                str(timeout_s),
            ],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        return {
            "status": "browser_opened",
            "message": "Opened a Chromium window at steuer-web.de/verwaltung. Sign in with your Buhl Account (including 2FA), then call `session_status`.",
        }


def build_client(
    *,
    mode: str = "management",
    product_year: Optional[int] = None,
    persist: bool = True,
) -> WisoClient:
    """Construct a ``WisoClient`` hydrated from ``state.json``."""
    data = load_state()
    rs = RestState.from_dict(data.get("rest_state"))
    cookies = data.get("cookies") or []
    user_agent = data.get("user_agent")
    app_secrets = data.get("app_secrets") or {}
    active = data.get("active_declaration") or {}
    py = product_year or int(active.get("product_year") or 2026)

    def _persist(client: WisoClient) -> None:
        if persist:
            save_state(
                rest_state=client.rest_state,
                cookies=client.export_cookies(),
                user_agent=client.user_agent,
                app_secrets=client.app_secrets_cache,
            )

    return WisoClient(
        mode=mode,
        product_year=py,
        rest_state=rs,
        cookies=cookies,
        user_agent=user_agent,
        app_secrets_cache=app_secrets,
        on_state_change=_persist if persist else None,
    )


def status() -> dict[str, Any]:
    """Check whether a stored session exists and is still accepted by the backend."""
    data = load_state()
    rs = RestState.from_dict(data.get("rest_state"))
    in_progress = is_login_in_progress()
    active = data.get("active_declaration")
    uid = rs.user_global_id or ""

    if not rs.is_logged_in:
        return {
            "logged_in": False,
            "valid": False,
            "login_in_progress": in_progress,
            "active_declaration": active,
            "has_editor_session": rs.has_editor_session,
        }

    valid = False
    error_msg = None
    try:
        with build_client(mode="management") as client:
            res = client.session_valid()
            valid = bool(res.get("result")) if isinstance(res, dict) else False
    except WisoError as exc:
        error_msg = str(exc)

    return {
        "logged_in": rs.is_logged_in,
        "valid": valid,
        "user_global_id_prefix": f"{uid[:8]}..." if uid else None,
        "has_editor_session": rs.has_editor_session,
        "active_declaration": active,
        "user_agent": data.get("user_agent"),
        "updated_at": data.get("updated_at"),
        "login_in_progress": in_progress,
        **({"error": error_msg} if error_msg else {}),
    }


def logout() -> dict[str, Any]:
    """Invalidate the stored ticket remotely (best-effort) and clear local state."""
    data = load_state()
    rs = RestState.from_dict(data.get("rest_state"))
    remote_ok = False
    if rs.is_logged_in:
        try:
            with build_client(mode="management", persist=False) as client:
                client.invalidate_ticket()
                remote_ok = True
        except Exception:
            pass
    clear_state()
    return {"logged_out": True, "remote_invalidated": remote_ok}
