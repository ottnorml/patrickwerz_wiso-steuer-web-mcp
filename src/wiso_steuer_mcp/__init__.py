"""WISO Steuer Web REST client, CLI, and MCP server (draft-only)."""

from .client import (
    AuthExpiredError,
    ExternalApiError,
    PasswordRequiredError,
    RestState,
    SessionConflictError,
    WisoClient,
    WisoError,
    product_year_for_type,
)
from .guardrails import (
    build_fill_preview,
    is_effectively_empty,
    prepare_wire_value,
    resolve_control,
)

__all__ = [
    "AuthExpiredError",
    "ExternalApiError",
    "PasswordRequiredError",
    "RestState",
    "SessionConflictError",
    "WisoClient",
    "WisoError",
    "build_fill_preview",
    "is_effectively_empty",
    "prepare_wire_value",
    "product_year_for_type",
    "resolve_control",
]
