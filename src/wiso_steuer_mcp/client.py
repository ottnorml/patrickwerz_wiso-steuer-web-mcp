"""HTTP client for WISO Steuer Web's cluster REST API.

This client intentionally omits all binding submission and form-filing endpoints
(``/filing/sendSignedElster``, ``/filing/sendABA``, ``/filing/generateForms``,
``/filing/cancelABA``, ``/filing/setABAFertigStatus``,
``/filing/sendElsterForAssessmentDiva``,
``/filing/sendSupportingDocumentsFilingDocumentElster``,
``/filing/sendSupportingDocumentsFilingDocumentABA``,
``/supportingDocuments/sendSupportingDocumentsElster``,
``/supportingDocuments/sendSupportingDocumentsABA``) so an agent can prepare,
validate, and preview a tax declaration draft without being able to file it.
"""

from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Optional
from urllib.parse import urlencode, urljoin

import httpx

DEFAULT_BASE_URL = "https://www.steuer-web.de"

MANAGEMENT_APP_ID = "RIA_LANDING"
MANAGEMENT_CLIENT_PREFIX = "web.fv."

EDITOR_CLIENT_PREFIX = "web.e."

ENV_MANAGEMENT_APP_SECRET = "WISO_MANAGEMENT_APP_SECRET"
ENV_EDITOR_APP_SECRET = "WISO_EDITOR_APP_SECRET"

_SCRIPT_SRC_RE = re.compile(r'<script[^>]+src=["\']([^"\']+)["\']', re.IGNORECASE)
_MGMT_SECRET_RE = re.compile(
    r'appId\s*=\s*[`"\']RIA_LANDING[`"\']\s*[,;]\s*this\.appSecret\s*=\s*[`"\']([^`"\']+)[`"\']'
)
_MGMT_SECRET_FALLBACK_RE = re.compile(
    r'RIA_LANDING.{0,80}?appSecret\s*[:=]\s*[`"\']([^`"\']+)[`"\']',
    re.DOTALL,
)
_EDITOR_SECRET_RE = re.compile(
    r'appId\s*=\s*[`"\']RIA_EDITOR_[^`"\']*[`"\']\s*[,;]\s*this\.appSecret\s*=\s*[`"\']([^`"\']+)[`"\']'
)
_EDITOR_SECRET_FALLBACK_RE = re.compile(
    r'RIA_EDITOR_.{0,80}?appSecret\s*[:=]\s*[`"\']([^`"\']+)[`"\']',
    re.DOTALL,
)

DEFAULT_FALLBACK_VERSION = "34.1.0-be8d5cc8b0"
DEFAULT_FALLBACK_CLUSTERS: dict[int, str] = {
    2027: "34010",
    2026: "33100",
    2025: "32120",
    2024: "31150",
    2023: "30170",
    2022: "29170",
    2021: "28170",
    2020: "27210",
}

APPLICATION_TAX_TYPES = {"FREIBETRAG", "FSE", "VA"}
SP_SESSION_REQUIRED_PREFIXES = (
    "/digitalCommunication",
    "/editor",
    "/filing",
    "/supportingDocuments",
    "/vast",
)
AUTH_REQUIRED_PREFIXES = ("/customer",)

SEARCH_TYPES_EDITOR_DEFAULT: tuple[str, ...] = (
    "DIALOG",
    "CONTENT",
    "VIDEO",
    "TEMPLATES",
    "HELP_ALL_ST",
)
SEARCH_TYPES_EDITOR_ADDITIONAL: tuple[str, ...] = (
    "HELP_GES",
    "HELP_URT",
    "HELP_BFH",
    "HELP_VERW",
)
SEARCH_TYPES_MANAGEMENT: tuple[str, ...] = (
    "HELP_ALL_ST",
    "VIDEO",
    "TEMPLATES",
)
VALID_SEARCH_TYPES: frozenset[str] = frozenset(
    {
        "DIALOG",
        "CONTENT",
        "VIDEO",
        "TEMPLATES",
        "HELP_GST",
        "HELP_EST",
        "HELP_UST",
        "HELP_ALL_ST",
        "HELP_GES",
        "HELP_URT",
        "HELP_BFH",
        "HELP_TEST",
        "HELP_ALL_LAW",
        "HELP_VERW",
        "ALL",
    }
)


def product_year_for_type(tax_type: str, tax_year: int) -> int:
    """Return the WISO product year backing ``(tax_type, tax_year)``."""
    return tax_year if tax_type.upper() in APPLICATION_TAX_TYPES else tax_year + 1


class WisoError(Exception):
    """Base error for WISO Steuer Web API and session failures."""

    kind = "api_error"

    def __init__(
        self,
        message: str,
        *,
        status_code: Optional[int] = None,
        error_reference: Optional[str] = None,
        payload: Any = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.error_reference = error_reference
        self.payload = payload

    def envelope(self) -> dict[str, Any]:
        err: dict[str, Any] = {"kind": self.kind, "message": str(self)}
        if self.status_code is not None:
            err["status_code"] = self.status_code
        if self.error_reference:
            err["error_reference"] = self.error_reference
        return {"error": err}


class AuthExpiredError(WisoError):
    """Raised when the Buhl SSO session is missing or expired (401/419)."""

    kind = "auth_expired"

    def envelope(self) -> dict[str, Any]:
        base = super().envelope()
        base["error"]["detail"] = {"login_tool": "initiate_login"}
        return base


class SessionConflictError(WisoError):
    """Raised when the declaration session was taken over on another device (410)."""

    kind = "session_conflict"


class PasswordRequiredError(WisoError):
    """Raised when a declaration requires a password or the password is wrong (452/453)."""

    kind = "password_required"


class ExternalApiError(WisoError):
    """Raised on backend business/ELSTER/API errors (555/558/559)."""

    kind = "external_api_error"


@dataclass
class RestState:
    """Mirrors the JSON payload carried in WISO's ``restState`` HTTP header."""

    app_id: str = MANAGEMENT_APP_ID
    app_secret: Optional[str] = None
    user_global_id: Optional[str] = None
    session_id: Optional[str] = None
    buhl_ticket: Optional[str] = None
    api_version: Optional[str] = None
    module_versions: dict[str, Any] = field(default_factory=dict)

    @property
    def is_logged_in(self) -> bool:
        return bool(self.buhl_ticket and self.user_global_id)

    @property
    def has_editor_session(self) -> bool:
        return bool(self.session_id)

    def to_header_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "appId": self.app_id,
        }
        if self.app_secret:
            data["appSecret"] = self.app_secret
        if self.user_global_id:
            data["userGlobalId"] = self.user_global_id
        if self.session_id:
            data["sessionId"] = self.session_id
        if self.buhl_ticket:
            data["buhlTicket"] = self.buhl_ticket
        return data

    def to_header_json(self) -> str:
        return json.dumps(self.to_header_dict(), separators=(",", ":"))

    def merge_from_header(self, raw_header: Optional[str]) -> bool:
        """Merge rotated ``restState`` fields from a response header."""
        if not raw_header:
            return False
        try:
            parsed = json.loads(raw_header)
        except json.JSONDecodeError:
            return False
        changed = False
        mapping = (
            ("userGlobalId", "user_global_id"),
            ("sessionId", "session_id"),
            ("buhlTicket", "buhl_ticket"),
            ("apiVersion", "api_version"),
        )
        for src_key, attr in mapping:
            if src_key in parsed:
                val = parsed[src_key] or None
                if getattr(self, attr) != val:
                    setattr(self, attr, val)
                    changed = True
        if isinstance(parsed.get("moduleVersions"), dict):
            self.module_versions = parsed["moduleVersions"]
        return changed

    def to_dict(self) -> dict[str, Any]:
        return {
            "appId": self.app_id,
            "appSecret": self.app_secret,
            "userGlobalId": self.user_global_id,
            "sessionId": self.session_id,
            "buhlTicket": self.buhl_ticket,
            "apiVersion": self.api_version,
        }

    @classmethod
    def from_dict(cls, data: Optional[dict[str, Any]]) -> "RestState":
        if not data:
            return cls()
        return cls(
            app_id=data.get("appId") or MANAGEMENT_APP_ID,
            app_secret=data.get("appSecret") or None,
            user_global_id=data.get("userGlobalId") or None,
            session_id=data.get("sessionId") or None,
            buhl_ticket=data.get("buhlTicket") or None,
            api_version=data.get("apiVersion") or None,
        )


def _extract_error_message(resp: httpx.Response) -> tuple[str, Optional[str], Any]:
    """Extract a readable message and errorReference from an error response."""
    text = resp.text.strip()
    try:
        payload = resp.json()
    except Exception:
        return (text[:400] or f"HTTP {resp.status_code}"), None, text

    if isinstance(payload, dict):
        ref = payload.get("errorReference")
        info = payload.get("info")
        if isinstance(info, dict) and info.get("userMessage"):
            return str(info["userMessage"]), ref, payload
        if payload.get("errorText"):
            return str(payload["errorText"]), ref, payload
        if payload.get("message"):
            return str(payload["message"]), ref, payload
    return f"HTTP {resp.status_code}", None, payload


def _flush_sse_event(
    event_name: Optional[str],
    data_lines: list[str],
    *,
    chunks: list[str],
    waiting_messages: list[str],
    errors: list[str],
    message_id: Optional[str],
) -> Optional[str]:
    if not data_lines and not event_name:
        return message_id
    payload = "\n".join(data_lines)
    etype = (event_name or "message").strip()
    if etype == "header":
        return payload.strip() or message_id
    if etype == "waitingForFirstChunk":
        if payload:
            waiting_messages.append(payload)
        return message_id
    if etype == "error":
        if payload:
            errors.append(payload)
        return message_id
    if etype == "message" and payload:
        if payload.startswith('"') and payload.endswith('"'):
            try:
                decoded = json.loads(payload)
                if isinstance(decoded, str):
                    payload = decoded
            except json.JSONDecodeError:
                pass
        chunks.append(payload)
    return message_id


class WisoClient:
    """Stateful client for WISO Steuer Web's cluster REST API."""

    def __init__(
        self,
        *,
        base_url: str = DEFAULT_BASE_URL,
        mode: str = "management",
        product_year: int = 2026,
        rest_state: Optional[RestState] = None,
        cookies: Optional[list[dict[str, Any]] | httpx.Cookies] = None,
        user_agent: Optional[str] = None,
        config_cache: Optional[dict[str, Any]] = None,
        versions_cache: Optional[dict[str, str]] = None,
        app_secrets_cache: Optional[dict[str, str]] = None,
        transport: Optional[httpx.BaseTransport] = None,
        on_state_change: Optional[Callable[["WisoClient"], None]] = None,
        timeout: float = 30.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.rest_state = rest_state or RestState()
        self.user_agent = user_agent
        self.config_cache: Optional[dict[str, Any]] = config_cache
        self.versions_cache: dict[str, str] = dict(versions_cache or {})
        self.app_secrets_cache: dict[str, str] = dict(app_secrets_cache or {})
        if self.rest_state.app_secret:
            if self.rest_state.app_id == MANAGEMENT_APP_ID:
                self.app_secrets_cache.setdefault("management", self.rest_state.app_secret)
            elif self.rest_state.app_id.startswith("RIA_EDITOR_"):
                self.app_secrets_cache.setdefault(
                    f"editor:{product_year}", self.rest_state.app_secret
                )
        self.on_state_change = on_state_change

        cookie_jar = httpx.Cookies()
        if isinstance(cookies, httpx.Cookies):
            cookie_jar = cookies
        elif isinstance(cookies, list):
            for c in cookies:
                name = c.get("name")
                value = c.get("value")
                if name and value is not None:
                    cookie_jar.set(
                        name,
                        value,
                        domain=c.get("domain", ""),
                        path=c.get("path", "/"),
                    )

        client_kwargs: dict[str, Any] = {
            "base_url": self.base_url,
            "cookies": cookie_jar,
            "timeout": timeout,
            "follow_redirects": True,
        }
        if self.user_agent:
            client_kwargs["headers"] = {"User-Agent": self.user_agent}
        if transport is not None:
            client_kwargs["transport"] = transport
        self._http = httpx.Client(**client_kwargs)
        self.mode = mode
        self.product_year = product_year
        self.set_mode(mode, product_year=product_year)

    def __enter__(self) -> "WisoClient":
        return self

    def __exit__(self, *_: Any) -> None:
        self.close()

    def close(self) -> None:
        self._http.close()

    def _secret_cache_key(self, mode: str, product_year: Optional[int] = None) -> str:
        if mode == "management":
            return "management"
        py = product_year or self.product_year
        return f"editor:{py}"

    def _cached_app_secret(
        self, mode: str, product_year: Optional[int] = None
    ) -> Optional[str]:
        key = self._secret_cache_key(mode, product_year)
        if key in self.app_secrets_cache:
            return self.app_secrets_cache[key]
        if mode == "editor" and "editor" in self.app_secrets_cache:
            return self.app_secrets_cache["editor"]
        env_var = ENV_MANAGEMENT_APP_SECRET if mode == "management" else ENV_EDITOR_APP_SECRET
        env_val = os.environ.get(env_var, "").strip()
        return env_val or None

    def _discover_app_secret(
        self, mode: str, product_year: Optional[int] = None
    ) -> str:
        cached = self._cached_app_secret(mode, product_year)
        if cached:
            return cached

        py = product_year or self.product_year
        page_path = "/" if mode == "management" else f"/web{py}/"
        patterns = (
            (_MGMT_SECRET_RE, _MGMT_SECRET_FALLBACK_RE)
            if mode == "management"
            else (_EDITOR_SECRET_RE, _EDITOR_SECRET_FALLBACK_RE)
        )

        try:
            html_resp = self._http.get(page_path)
            html_resp.raise_for_status()
        except Exception as exc:
            env_var = ENV_MANAGEMENT_APP_SECRET if mode == "management" else ENV_EDITOR_APP_SECRET
            raise WisoError(
                f"Failed to fetch {page_path} for runtime appSecret discovery: {exc}. "
                f"You can also provide {env_var}."
            ) from exc

        scripts = [
            urljoin(page_path, src)
            for src in _SCRIPT_SRC_RE.findall(html_resp.text)
            if src.split("?", 1)[0].endswith(".js")
        ]
        # Prefer main-*.js bundles where Angular stores the REST client configuration.
        scripts.sort(key=lambda u: (0 if "/main-" in u or u.startswith("main-") else 1))

        for script_url in scripts:
            try:
                js_resp = self._http.get(script_url)
                js_resp.raise_for_status()
            except Exception:
                continue
            js_text = js_resp.text
            for pat in patterns:
                match = pat.search(js_text)
                if match:
                    secret = match.group(1)
                    key = self._secret_cache_key(mode, py)
                    self.app_secrets_cache[key] = secret
                    if self.on_state_change is not None:
                        self.on_state_change(self)
                    return secret

        env_var = ENV_MANAGEMENT_APP_SECRET if mode == "management" else ENV_EDITOR_APP_SECRET
        raise WisoError(
            f"Could not discover WISO {mode} appSecret from {page_path} JS bundles. "
            f"Set {env_var} as an override if needed."
        )

    def set_mode(self, mode: str, product_year: Optional[int] = None) -> None:
        """Switch credentials between Management (``RIA_LANDING``) and Editor."""
        if product_year is not None:
            self.product_year = product_year
        if mode == "management":
            self.mode = "management"
            self.rest_state.app_id = MANAGEMENT_APP_ID
            self.rest_state.app_secret = self._cached_app_secret("management", self.product_year)
        elif mode == "editor":
            self.mode = "editor"
            self.rest_state.app_id = f"RIA_EDITOR_{self.product_year}"
            self.rest_state.app_secret = self._cached_app_secret("editor", self.product_year)
        else:
            raise ValueError(f"Unsupported mode: {mode!r}")

    def export_cookies(self) -> list[dict[str, Any]]:
        """Export current cookie jar entries as serializable dicts."""
        out: list[dict[str, Any]] = []
        for cookie in self._http.cookies.jar:
            out.append(
                {
                    "name": cookie.name,
                    "value": cookie.value,
                    "domain": cookie.domain,
                    "path": cookie.path,
                    "secure": cookie.secure,
                }
            )
        return out

    def _fetch_json_asset(self, path: str) -> Any:
        resp = self._http.get(path, params={"t": str(int(time.time() * 1000))})
        resp.raise_for_status()
        return resp.json()

    def ensure_bootstrap(self) -> None:
        """Load ``/config.json`` and version manifests lazily."""
        if self.config_cache is None:
            self.config_cache = self._fetch_json_asset("/config.json")
        if "fv" not in self.versions_cache:
            try:
                v = self._fetch_json_asset("/version.json")
                if isinstance(v, dict) and v.get("version"):
                    self.versions_cache["fv"] = str(v["version"])
            except Exception:
                self.versions_cache["fv"] = DEFAULT_FALLBACK_VERSION
        ed_key = f"web{self.product_year}"
        if self.mode == "editor" and ed_key not in self.versions_cache:
            try:
                v = self._fetch_json_asset(f"/{ed_key}/version.json")
                if isinstance(v, dict) and v.get("version"):
                    self.versions_cache[ed_key] = str(v["version"])
            except Exception:
                self.versions_cache[ed_key] = self.versions_cache.get(
                    "fv", DEFAULT_FALLBACK_VERSION
                )
        if not self.rest_state.app_secret:
            self.rest_state.app_secret = self._discover_app_secret(
                self.mode, self.product_year
            )

    def _settings_for_year(self, product_year: int) -> dict[str, Any]:
        self.ensure_bootstrap()
        assert self.config_cache is not None
        merged = dict(self.config_cache.get("global") or {})
        year_cfg = self.config_cache.get(str(product_year - 1))
        if isinstance(year_cfg, dict):
            merged.update(year_cfg)
        return merged

    def resolve_cluster(self, product_year: Optional[int] = None) -> str:
        py = product_year or self.product_year
        settings = self._settings_for_year(py)
        cluster = settings.get("cluster") or DEFAULT_FALLBACK_CLUSTERS.get(py)
        if not cluster:
            raise WisoError(f"No cluster configured for productYear={py}")
        return str(cluster)

    def _client_id(self) -> str:
        if self.mode == "editor":
            ver = self.versions_cache.get(f"web{self.product_year}") or self.versions_cache.get(
                "fv", DEFAULT_FALLBACK_VERSION
            )
            return f"{EDITOR_CLIENT_PREFIX}{ver}"
        ver = self.versions_cache.get("fv", DEFAULT_FALLBACK_VERSION)
        return f"{MANAGEMENT_CLIENT_PREFIX}{ver}"

    def _prepare_request(
        self,
        service: str,
        endpoint: str,
        *,
        params: Optional[dict[str, Any]] = None,
        extra_headers: Optional[dict[str, str]] = None,
        product_year: Optional[int] = None,
        requires_auth: Optional[bool] = None,
        requires_sp_session: Optional[bool] = None,
    ) -> tuple[str, dict[str, str], dict[str, Any]]:
        if requires_sp_session is None:
            requires_sp_session = service in SP_SESSION_REQUIRED_PREFIXES
        if requires_auth is None:
            requires_auth = service in AUTH_REQUIRED_PREFIXES

        if requires_sp_session and not self.rest_state.has_editor_session:
            raise WisoError(
                "No active editor sessionId. Call open_declaration or start_sample_declaration first."
            )
        if requires_auth and not self.rest_state.is_logged_in:
            raise AuthExpiredError(
                "Not logged in to WISO Steuer. Call `initiate_login` or run `wiso-steuer login`.",
                status_code=401,
            )

        py = product_year or self.product_year
        settings = self._settings_for_year(py)
        cluster = self.resolve_cluster(py)

        query: dict[str, Any] = {k: v for k, v in (params or {}).items() if v is not None}
        query["t"] = str(int(time.time() * 1000))
        url = f"/cluster/{cluster}/rest{service}/{endpoint}"

        headers: dict[str, str] = {
            "restState": self.rest_state.to_header_json(),
            "clientId": self._client_id(),
            "Accept": "application/json, text/plain, */*",
        }
        version_color = settings.get("versionColor")
        if not settings.get("wsBackend") and version_color:
            headers["AppVersionColor"] = str(version_color)
        if extra_headers:
            headers.update(extra_headers)
        return url, headers, query

    def _handle_response_status_and_state(self, resp: httpx.Response) -> None:
        rs_hdr = resp.headers.get("reststate") or resp.headers.get("restState")
        rotated = self.rest_state.merge_from_header(rs_hdr)
        if (rotated or resp.cookies) and self.on_state_change is not None:
            self.on_state_change(self)

        if resp.status_code in (401, 419):
            msg, ref, payload = _extract_error_message(resp)
            raise AuthExpiredError(
                f"Session expired or unauthenticated ({msg}). Call `initiate_login` or run `wiso-steuer login`.",
                status_code=resp.status_code,
                error_reference=ref,
                payload=payload,
            )
        if resp.status_code == 410:
            msg, ref, payload = _extract_error_message(resp)
            raise SessionConflictError(
                f"Declaration session closed or opened elsewhere ({msg}).",
                status_code=410,
                error_reference=ref,
                payload=payload,
            )
        if resp.status_code in (452, 453):
            msg, ref, payload = _extract_error_message(resp)
            raise PasswordRequiredError(
                msg,
                status_code=resp.status_code,
                error_reference=ref,
                payload=payload,
            )
        if resp.status_code in (555, 558, 559):
            msg, ref, payload = _extract_error_message(resp)
            raise ExternalApiError(
                msg,
                status_code=resp.status_code,
                error_reference=ref,
                payload=payload,
            )
        if resp.status_code >= 400:
            msg, ref, payload = _extract_error_message(resp)
            raise WisoError(
                msg,
                status_code=resp.status_code,
                error_reference=ref,
                payload=payload,
            )

    def _request(
        self,
        method: str,
        service: str,
        endpoint: str,
        *,
        params: Optional[dict[str, Any]] = None,
        json_body: Any = None,
        form_body: Optional[dict[str, Any]] = None,
        files: Any = None,
        data_fields: Optional[dict[str, Any]] = None,
        extra_headers: Optional[dict[str, str]] = None,
        product_year: Optional[int] = None,
        requires_auth: Optional[bool] = None,
        requires_sp_session: Optional[bool] = None,
        expect_bytes: bool = False,
        expect_text: bool = False,
    ) -> Any:
        url, headers, query = self._prepare_request(
            service,
            endpoint,
            params=params,
            extra_headers=extra_headers,
            product_year=product_year,
            requires_auth=requires_auth,
            requires_sp_session=requires_sp_session,
        )

        req_kwargs: dict[str, Any] = {"params": query, "headers": headers}
        if files is not None:
            req_kwargs["files"] = files
            if data_fields:
                req_kwargs["data"] = {
                    k: str(v) for k, v in data_fields.items() if v is not None
                }
        elif form_body is not None:
            headers["Content-Type"] = "application/x-www-form-urlencoded;charset=utf-8"
            cleaned = {k: v for k, v in form_body.items() if v is not None}
            req_kwargs["content"] = urlencode(cleaned, doseq=True)
        elif json_body is not None:
            headers["Content-Type"] = "application/json;charset=utf-8"
            req_kwargs["json"] = json_body

        resp = self._http.request(method, url, **req_kwargs)
        self._handle_response_status_and_state(resp)

        if expect_bytes:
            return resp.content
        if expect_text:
            return resp.text
        if not resp.content:
            return {}
        try:
            return resp.json()
        except Exception:
            return resp.text

    # ------------------------------------------------------------------
    # Config, Auth & Session Lifecycle
    # ------------------------------------------------------------------

    def get_tax_years(self) -> Any:
        return self._request("GET", "/customer", "getTaxYears", requires_auth=False)

    def get_sample_session_types(self, product_year: Optional[int] = None) -> Any:
        py = product_year or self.product_year
        return self._request(
            "GET",
            "/config",
            "getSampleSessionTypes",
            params={"productYear": py},
            product_year=py,
            requires_auth=False,
        )

    def session_valid(self, product_year: Optional[int] = None) -> dict[str, Any]:
        return self._request(
            "GET",
            "/customer",
            "sessionValid",
            product_year=product_year,
            requires_auth=False,
        )

    def session_keep_alive(self, check_sp_session: bool = False) -> Any:
        return self._request(
            "POST",
            "/customer",
            "sessionKeepAlive",
            form_body={"checkSPSession": str(check_sp_session).lower()},
        )

    def get_user_information(self) -> Any:
        return self._request("GET", "/membership", "getUserInformation", requires_auth=True)

    def get_user_agreements(self) -> Any:
        return self._request("GET", "/membership", "getUserAgreements", requires_auth=True)

    def set_agreement(
        self,
        document_type: str = "DATENSCHUTZ",
        agreed_to_newsletters: Optional[bool] = None,
    ) -> Any:
        body: dict[str, Any] = {"documentType": document_type}
        if agreed_to_newsletters is not None:
            body["agreedToNewsletters"] = str(agreed_to_newsletters).lower()
        return self._request("POST", "/membership", "setAgreement", form_body=body, requires_auth=True)

    def invalidate_ticket(self) -> Any:
        res = self._request("POST", "/membership", "invalidateTicket", form_body={}, requires_auth=True)
        self.rest_state.buhl_ticket = None
        self.rest_state.user_global_id = None
        self.rest_state.session_id = None
        if self.on_state_change is not None:
            self.on_state_change(self)
        return res

    # ------------------------------------------------------------------
    # Declarations CRUD & Sample Sessions
    # ------------------------------------------------------------------

    def get_tax_declarations(self, tax_year: Optional[int] = None) -> Any:
        params = {"taxYear": tax_year} if tax_year is not None else None
        return self._request("GET", "/customer", "getTaxDeclarations", params=params)

    def new_tax_declaration(
        self,
        *,
        tax_year: int = 2025,
        tax_type: str = "EST",
        title: Optional[str] = None,
    ) -> dict[str, Any]:
        py = product_year_for_type(tax_type, tax_year)
        payload: dict[str, Any] = {"taxYear": tax_year, "taxType": tax_type}
        if title:
            payload["title"] = title
        return self._request("POST", "/customer", "newTaxDeclaration", json_body=payload, product_year=py)

    def load_tax_declaration(
        self,
        declaration_id: int,
        *,
        password: Optional[str] = None,
        product_year: Optional[int] = None,
    ) -> dict[str, Any]:
        py = product_year or self.product_year
        self.set_mode("editor", product_year=py)
        body: dict[str, Any] = {"id": declaration_id}
        if password is not None:
            body["password"] = password
        return self._request(
            "POST",
            "/customer",
            "loadTaxDeclaration",
            form_body=body,
            product_year=py,
        )

    def store_tax_declaration(self, *, close: bool = False) -> Any:
        return self._request(
            "POST",
            "/customer",
            "storeTaxDeclaration",
            form_body={"close": str(close).lower()},
        )

    def close_tax_declaration(
        self,
        declaration_id: int,
        *,
        product_year: Optional[int] = None,
    ) -> Any:
        return self._request(
            "POST",
            "/customer",
            "closeTaxDeclaration",
            form_body={"id": declaration_id},
            product_year=product_year,
        )

    def rename_tax_declaration(self, declaration_id: int, title: str, tax_type: str = "EST") -> Any:
        return self._request(
            "POST",
            "/customer",
            "renameTaxDeclaration",
            form_body={"id": declaration_id, "title": title, "taxType": tax_type},
        )

    def delete_tax_declaration(
        self,
        declaration_id: int,
        *,
        immediate: bool = False,
        force_delete: bool = False,
    ) -> Any:
        return self._request(
            "POST",
            "/customer",
            "deleteTaxDeclaration",
            form_body={
                "id": declaration_id,
                "immediate": str(immediate).lower(),
                "forceDelete": str(force_delete).lower(),
            },
        )

    def migrate_previous_year_tax_declaration(
        self,
        source_declaration_id: int,
        *,
        target_tax_year: int = 2025,
        target_tax_type: str = "EST",
        title: Optional[str] = None,
        password: Optional[str] = None,
        person_to_keep_after_separation: Optional[str] = None,
    ) -> dict[str, Any]:
        py = product_year_for_type(target_tax_type, target_tax_year)
        body: dict[str, Any] = {
            "id": source_declaration_id,
            "targetTaxType": target_tax_type,
        }
        if title:
            body["title"] = title
        if password:
            body["password"] = password
        if person_to_keep_after_separation:
            body["personToKeepAfterSeparation"] = person_to_keep_after_separation
        return self._request(
            "POST",
            "/customer",
            "migratePreviousYearTaxDeclaration",
            form_body=body,
            product_year=py,
        )

    def start_sample_session(
        self,
        sample_type: str = "SINGLE",
        *,
        product_year: Optional[int] = None,
    ) -> dict[str, Any]:
        py = product_year or self.product_year
        self.set_mode("editor", product_year=py)
        return self._request(
            "POST",
            "/customer",
            "startSampleSession",
            form_body={"type": sample_type},
            product_year=py,
            requires_auth=False,
        )

    def close_tmp_session(self) -> Any:
        res = self._request(
            "POST",
            "/customer",
            "closeTmpSession",
            form_body={},
            requires_auth=False,
        )
        self.rest_state.session_id = None
        if self.on_state_change is not None:
            self.on_state_change(self)
        return res

    # ------------------------------------------------------------------
    # Editor Navigation, Dialogs & Mutations
    # ------------------------------------------------------------------

    def get_navigation(
        self,
        dialog_path: Optional[str] = None,
        *,
        evaluate_editing_state: bool = True,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"evaluateEditingState": str(evaluate_editing_state).lower()}
        if dialog_path is not None:
            params["dialogPath"] = dialog_path
        return self._request("GET", "/editor", "getNavigation", params=params)

    def get_navigation_subtree(
        self,
        dialog_path: str,
        *,
        evaluate_editing_state: bool = True,
    ) -> dict[str, Any]:
        return self._request(
            "GET",
            "/editor",
            "getNavigationRoot2Subtree",
            params={
                "dialogPath": dialog_path,
                "evaluateEditingState": str(evaluate_editing_state).lower(),
            },
        )

    def get_addable_topic_groups(self) -> Any:
        return self._request("GET", "/editor", "getAddableTopicGroups")

    def get_overview_info(self, dialog_path: str) -> dict[str, Any]:
        return self._request(
            "GET",
            "/editor",
            "getOverviewInfo",
            params={"dialogPath": dialog_path, "withVideo": "true"},
        )

    def get_dialog(self, dialog_path: Optional[str] = None) -> dict[str, Any]:
        params = {"dialogPath": dialog_path} if dialog_path is not None else None
        return self._request("GET", "/editor", "getDialog", params=params)

    def update_value(
        self,
        *,
        control_name: str,
        dialog_path: str,
        value: Any,
        check_post_edit: bool = True,
        response_only_changes: bool = True,
    ) -> dict[str, Any]:
        payload = {
            "controlName": control_name,
            "dialogPath": dialog_path,
            "value": value,
            "checkPostEdit": check_post_edit,
            "responseOnlyChanges": response_only_changes,
        }
        return self._request("POST", "/editor", "updateValue", json_body=payload)

    def execute_action(
        self,
        *,
        control_name: str,
        action: Any,
        dialog_path: str,
        check_post_edit: bool = True,
        response_only_changes: bool = True,
        parameter: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "controlName": control_name,
            "action": action,
            "dialogPath": dialog_path,
            "checkPostEdit": check_post_edit,
            "responseOnlyChanges": response_only_changes,
        }
        if parameter is not None:
            payload["parameter"] = parameter
        return self._request("POST", "/editor", "executeAction", json_body=payload)

    def post_edit(
        self,
        *,
        control: str,
        dialog_path: str,
        user_answer: str = "YES",
        with_undo: bool = False,
        response_only_changes: bool = False,
    ) -> dict[str, Any]:
        return self._request(
            "POST",
            "/editor",
            "postEdit",
            json_body={
                "control": control,
                "dialogPath": dialog_path,
                "userAnswer": user_answer,
                "withUndo": with_undo,
                "responseOnlyChanges": response_only_changes,
            },
        )

    def check_dialog(
        self,
        target_dialog_path: Optional[str] = None,
        *,
        button_id: str = "ID_BTNOK",
        navigation_direction: Optional[str] = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "buttonId": button_id,
            "options": {
                "allowError": False,
                "allowTip": False,
                "allowGenerated": False,
                "afterQuestionModeComplete": False,
            },
        }
        if navigation_direction:
            payload["navigationDirection"] = navigation_direction
        elif target_dialog_path:
            payload["targetDialogPath"] = target_dialog_path
        return self._request(
            "POST",
            "/editor",
            "checkDialog",
            json_body=payload,
        )

    def copy_table_row(
        self,
        *,
        control_name: str,
        dialog_path: str,
        row_index: int,
    ) -> dict[str, Any]:
        return self._request(
            "POST",
            "/editor",
            "copyTableRow",
            json_body={
                "controlName": control_name,
                "dialogPath": dialog_path,
                "row": row_index,
                "responseOnlyChanges": True,
                "checkPostEdit": True,
            },
        )

    def delete_table_rows(
        self,
        *,
        control_name: str,
        dialog_path: str,
        rows: list[int],
        check_post_edit: bool = True,
        response_only_changes: bool = True,
    ) -> dict[str, Any]:
        return self._request(
            "POST",
            "/editor",
            "deleteTableRows",
            json_body={
                "rows": rows,
                "dialogPath": dialog_path,
                "controlName": control_name,
                "responseOnlyChanges": response_only_changes,
                "checkPostEdit": check_post_edit,
            },
        )

    def get_tax_value(self, tax_value_type: str = "END_BETRAG") -> dict[str, Any]:
        return self._request(
            "GET",
            "/editor",
            "getTaxValue",
            params={"taxValueType": tax_value_type},
        )

    def get_tax_value_html(self) -> str:
        return self._request("GET", "/editor", "getTaxValueHTML", expect_text=True)

    def validate_all(self, validation_mode: str = "CHECK_AND_OPTIMIZE") -> dict[str, Any]:
        return self._request(
            "GET",
            "/editor",
            "validateAll",
            params={"validationMode": validation_mode},
        )

    def get_dialogs_by_state(self, dialog_state: str = "ES_GENERATED") -> list[dict[str, Any]]:
        res = self._request(
            "GET",
            "/editor",
            "getDialogsByState",
            params={"dialogState": dialog_state},
        )
        return res if isinstance(res, list) else []

    def get_deep_link_options(self, validation_mode: str = "CHECK_AND_OPTIMIZE") -> dict[str, Any]:
        res = self._request(
            "GET",
            "/editor",
            "getDeepLinkOptions",
            params={"validationMode": validation_mode},
        )
        return res if isinstance(res, dict) else {}

    def get_personal_data(self) -> Any:
        return self._request("GET", "/editor", "getPersonalData")

    # ------------------------------------------------------------------
    # Search (/search)
    # ------------------------------------------------------------------

    def get_search_keywords(self, term: str) -> list[str]:
        """Return official WISO search keyword suggestions for ``term``."""
        cleaned = term.strip()
        if not cleaned:
            return []
        res = self._request(
            "GET",
            "/search",
            "getSearchKeywords",
            params={"term": cleaned},
            requires_auth=False,
            requires_sp_session=False,
        )
        return [str(x) for x in res] if isinstance(res, list) else []

    def search(
        self,
        term: str,
        *,
        search_types: Optional[list[str] | tuple[str, ...]] = None,
        include_legal: bool = False,
    ) -> list[dict[str, Any]]:
        """Search WISO Steuer Web dialogs, entered data, help articles, templates, and videos."""
        cleaned = term.strip()
        if not cleaned:
            return []

        if search_types is None:
            if self.mode == "editor" or self.rest_state.has_editor_session:
                types = list(SEARCH_TYPES_EDITOR_DEFAULT)
            else:
                types = list(SEARCH_TYPES_MANAGEMENT)
            if include_legal:
                types.extend(t for t in SEARCH_TYPES_EDITOR_ADDITIONAL if t not in types)
        else:
            types = [t.strip().upper() for t in search_types if t and t.strip()]
            if not types:
                raise WisoError("search_types must contain at least one valid search type.")
            invalid = [t for t in types if t not in VALID_SEARCH_TYPES]
            if invalid:
                raise WisoError(
                    f"Unsupported search type(s): {', '.join(invalid)}. "
                    f"Valid types: {', '.join(sorted(VALID_SEARCH_TYPES))}"
                )

        res = self._request(
            "GET",
            "/search",
            "search",
            params={"term": cleaned, "type": types},
            requires_auth=False,
            requires_sp_session=False,
        )
        return res if isinstance(res, list) else []

    # ------------------------------------------------------------------
    # Draft Preview (NO SUBMISSION)
    # ------------------------------------------------------------------

    def get_filing_info(self, *, for_partner: bool = False) -> Any:
        return self._request(
            "GET",
            "/filing",
            "getFilingInfo",
            params={"forPartner": str(for_partner).lower()},
        )

    def download_preview_pdf(
        self,
        *,
        document_type: str = "VORSCHAU",
        for_partner: bool = False,
        with_certificate: bool = False,
        addition_by_mail: bool = False,
    ) -> bytes:
        return self._request(
            "GET",
            "/filing",
            "downloadTaxDeclarationPreviewDocument",
            params={
                "type": document_type,
                "forPartner": str(for_partner).lower(),
                "withCertificate": str(with_certificate).lower(),
                "additionByMail": str(addition_by_mail).lower(),
            },
            expect_bytes=True,
        )

    # ------------------------------------------------------------------
    # AST (Steuer-Abruf), Steuer-Box & DMS
    # ------------------------------------------------------------------

    def get_ast_status(self, steuer_id: Optional[str] = None, api_year: Optional[int] = None) -> Any:
        params: dict[str, Any] = {}
        if steuer_id:
            params["steuerID"] = steuer_id
        if api_year is not None:
            params["apiYear"] = api_year
        return self._request("GET", "/ast", "getDedicatedStatus", params=params, requires_auth=True)

    def get_ast_records(self, tax_year: Optional[int] = None, steuer_id: Optional[str] = None) -> Any:
        params: dict[str, Any] = {}
        if tax_year is not None:
            params["taxYear"] = tax_year
        if steuer_id:
            params["steuerID"] = steuer_id
        return self._request("GET", "/ast", "getRecords", params=params, requires_auth=True)

    def get_elster_certificates(self) -> list[dict[str, Any]]:
        res = self._request("GET", "/customer", "getElsterCertificates", requires_auth=True)
        return res if isinstance(res, list) else []

    def get_vast_session_status(self) -> dict[str, Any]:
        res = self._request("GET", "/vast", "getVaStSessionStatus")
        return res if isinstance(res, dict) else {}

    def start_vast_assistent(
        self,
        *,
        ast_steuer_ids: Optional[list[str]] = None,
        certificate_requests: Optional[list[dict[str, Any]]] = None,
        test_mode: bool = False,
    ) -> dict[str, Any]:
        payload = {
            "ast": ast_steuer_ids or [],
            "vast": certificate_requests or [],
            "testMode": test_mode,
        }
        res = self._request("POST", "/vast", "startVaStAssistent", json_body=payload)
        return res if isinstance(res, dict) else {}

    def get_vast_records(
        self,
        *,
        record_type: str = "ALLE",
        previous_tax_year: bool = False,
    ) -> Any:
        return self._request(
            "GET",
            "/vast",
            "getVaStRecords",
            params={
                "vaStRecordType": record_type,
                "previousTaxYear": str(previous_tax_year).lower(),
            },
        )

    def end_vast_assistent(self, *, accept_changes: bool = False) -> Any:
        return self._request(
            "POST",
            "/vast",
            "endVaStAssistent",
            form_body={"acceptChanges": str(accept_changes).lower()},
        )

    def get_steuer_box_state(self) -> Any:
        return self._request("GET", "/steuerBox", "state", requires_auth=True)

    def get_steuer_box_tax_categories(self, category_type: str = "OVERVIEW") -> Any:
        return self._request(
            "GET",
            "/steuerBox",
            "taxCategories",
            params={"categoryType": category_type},
            requires_auth=True,
        )

    def get_steuer_box_items(
        self,
        *,
        item_types: Optional[list[str]] = None,
        only_tax_relevant: bool = False,
        tax_year: Optional[int] = None,
    ) -> Any:
        item_filter: dict[str, Any] = {"onlyTaxRelevant": only_tax_relevant}
        if tax_year is not None:
            item_filter["taxYear"] = tax_year
        payload = {
            "itemTypes": item_types or ["DMS_DOCUMENT", "BOOKING"],
            "itemFilter": item_filter,
        }
        return self._request("POST", "/steuerBox", "items", json_body=payload, requires_auth=True)

    def upload_dms_document(
        self,
        file_path: str | Path,
        *,
        title: Optional[str] = None,
        tax_year: Optional[int] = None,
    ) -> Any:
        p = Path(file_path).expanduser().resolve()
        if not p.is_file():
            raise WisoError(f"File not found: {p}")
        data_bytes = p.read_bytes()
        fields: dict[str, Any] = {
            "name": title or p.name,
            "contentLength": len(data_bytes),
        }
        if tax_year is not None:
            fields["taxYear"] = tax_year
        return self._request(
            "POST",
            "/dms",
            "documents",
            files={"file": (p.name, data_bytes, "application/octet-stream")},
            data_fields=fields,
            requires_auth=True,
        )

    def assign_steuer_box_items_to_dialog(self, item_refs: list[dict[str, Any]]) -> Any:
        payload = json.dumps({"steuerBoxItemRefs": item_refs, "dmsDocumentsChecked": True})
        return self._request(
            "POST",
            "/editor",
            "assignSteuerBoxItemsToDialog",
            files={"requestData": (None, payload, "application/json")},
        )

    # ------------------------------------------------------------------
    # SteuerGPT (/steuerKi)
    # ------------------------------------------------------------------

    def get_steuer_gpt_chats(
        self,
        *,
        order: str = "-last_interaction_time",
        include_hidden: bool = False,
    ) -> list[dict[str, Any]]:
        res = self._request(
            "GET",
            "/steuerKi",
            "answers/chat",
            params={"order": order, "includeHidden": str(include_hidden).lower()},
            requires_auth=True,
        )
        return res if isinstance(res, list) else []

    def get_steuer_gpt_chat_params(self, *, dialog_path: Optional[str] = None) -> dict[str, Any]:
        params = {"dialogPath": dialog_path} if dialog_path else None
        res = self._request(
            "GET",
            "/steuerKi",
            "answers/chat/params",
            params=params,
            requires_auth=True,
        )
        return res if isinstance(res, dict) else {}

    def create_steuer_gpt_chat(
        self,
        name: str,
        *,
        meta: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        res = self._request(
            "POST",
            "/steuerKi",
            "answers/chat",
            json_body={"name": name[:255], "meta": meta},
            requires_auth=True,
        )
        return res if isinstance(res, dict) else {}

    def get_steuer_gpt_messages(self, chat_id: str) -> list[dict[str, Any]]:
        res = self._request(
            "GET",
            "/steuerKi",
            f"answers/chat/{chat_id}/messages",
            requires_auth=True,
        )
        return res if isinstance(res, list) else []

    def get_steuer_gpt_message(self, chat_id: str, message_id: str) -> dict[str, Any]:
        res = self._request(
            "GET",
            "/steuerKi",
            f"answers/chat/{chat_id}/message/{message_id}",
            requires_auth=True,
        )
        return res if isinstance(res, dict) else {}

    def delete_steuer_gpt_chat(self, chat_id: str) -> Any:
        return self._request(
            "DELETE",
            "/steuerKi",
            f"answers/chat/{chat_id}",
            requires_auth=True,
        )

    def search_steuer_gpt_dialogs(
        self,
        *,
        citation_context_paths: Optional[list[str]] = None,
        section_context_paths: Optional[list[str]] = None,
    ) -> Any:
        return self._request(
            "POST",
            "/steuerKi",
            "search/dialogs",
            form_body={
                "citationContextPath": citation_context_paths or [],
                "sectionContextPath": section_context_paths or [],
            },
            requires_auth=True,
        )

    def send_steuer_gpt_message(
        self,
        chat_id: str,
        content: str,
        *,
        source: Optional[str] = None,
        timeout: float = 120.0,
    ) -> dict[str, Any]:
        url, headers, query = self._prepare_request(
            "/steuerKi",
            f"answers/chat/{chat_id}/message",
            extra_headers={
                "Accept": "text/event-stream",
                "Cache-Control": "no-cache",
                "Content-Type": "application/json;charset=utf-8",
            },
            requires_auth=True,
            requires_sp_session=False,
        )
        body: dict[str, Any] = {"content": content}
        if source is not None:
            body["source"] = source

        chunks: list[str] = []
        waiting_messages: list[str] = []
        errors: list[str] = []
        message_id: Optional[str] = None

        with self._http.stream(
            "POST",
            url,
            params=query,
            headers=headers,
            json=body,
            timeout=timeout,
        ) as resp:
            if resp.status_code >= 400:
                resp.read()
            self._handle_response_status_and_state(resp)

            message_id = resp.headers.get("x-message-id") or resp.headers.get("X-Message-Id")
            event_name: Optional[str] = None
            data_lines: list[str] = []

            for raw_line in resp.iter_lines():
                line = raw_line.rstrip("\r")
                if line == "":
                    message_id = _flush_sse_event(
                        event_name,
                        data_lines,
                        chunks=chunks,
                        waiting_messages=waiting_messages,
                        errors=errors,
                        message_id=message_id,
                    )
                    event_name = None
                    data_lines = []
                elif line.startswith(":"):
                    continue
                elif line.startswith("event:"):
                    event_name = line[6:].strip()
                elif line.startswith("data:"):
                    val = line[5:]
                    if val.startswith(" "):
                        val = val[1:]
                    data_lines.append(val)

            message_id = _flush_sse_event(
                event_name,
                data_lines,
                chunks=chunks,
                waiting_messages=waiting_messages,
                errors=errors,
                message_id=message_id,
            )

        return {
            "chat_id": chat_id,
            "message_id": message_id,
            "content": "".join(chunks),
            "waiting_messages": waiting_messages,
            "errors": errors,
        }
