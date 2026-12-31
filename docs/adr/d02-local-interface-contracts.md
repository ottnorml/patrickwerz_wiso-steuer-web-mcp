---
type: Architecture Decision
status: draft
title: D02 — Local interface contracts
description: Observable setup, doctor, login and installed stdio behavior.
tags:
- architecture
- cli
- security
sources:
- id: browser
  resource: https://playwright.dev/python/docs/browsers
  title: Playwright browser provisioning
- id: migration
  resource: https://py.sdk.modelcontextprotocol.io/v2/migration/
  title: MCP SDK v2 migration and connection modes
- id: stdio
  resource: https://py.sdk.modelcontextprotocol.io/v2/client/transports/
  title: MCP client transports
---

# D02 — Local interface contracts

Status: proposed. T02; R02–R04, R06–R08, R10, R12, R14, R15; A02–A04, A08, A12, A14, A15. Approval pending.

## Context and options

The [core specification](../../specs/001-core/spec.md) documents the existing Typer JSON interface, session persistence, optional browser and premature background success. Retain the shared CLI/MCP implementation and `WisoError.envelope()`. The existing envelope is `{"error":{"kind":"...","message":"..."}}`; operational CLI failures exit 1. Existing session status can call WISO and mutate local state; it is not an offline doctor.

Choose between a small shared local preflight/provisioning boundary and separate CLI/MCP implementations; choose between offline static browser inspection and invoking the Playwright driver. Separate implementations drift. Invoking the driver in doctor violates R03: inspection of installed Playwright 1.57.0 showed that its sync context starts a subprocess.

For background login, consider trusting an MCP argument, a separate local operator action, or adding an approval service. Choose the separate local action. A tool call or caller-supplied flag is not independent consent. No new service, permanent opt-in or remote login launcher is needed.

## Proposed decision and contract

These commands and result shapes are proposed, not implemented. Keep existing command names, arguments and tool schemas where safe; add only `setup`, `doctor` and, in T05, `login --background` to the CLI. Keep `login --timeout` and `initiate_login(timeout_s=300)`; validate a positive integer timeout (seconds, default 300) before any process or state action.

### Output and exit codes

CLI operations emit one JSON document on stdout (except help and framework argument-usage errors); prompts and sanitized diagnostics go to stderr. MCP stdout contains only protocol frames. On a completed operational error, use the existing envelope with a stable `kind` and safe `message`; optional `detail` contains only enumerated reason or actionable command names, never raw subprocess output, user IDs, private paths, tickets or cookie values. Preserve existing HTTP error kinds and status-code fields for unrelated operations.

| Exit | Meaning |
| --- | --- |
| 0 | Completed successfully; doctor passed required local checks, or an explicitly authorized background attempt was started (not authenticated). |
| 1 | Operational failure, missing/unsafe prerequisite, denied or cancelled action, timeout, or doctor reported a blocking finding. |
| 2 | Invalid CLI usage (Typer/Click convention). |

An externally interrupted process may not emit JSON and may exit with a signal-specific status; no caller may infer success from silence. Controlled interruption returns a cancelled failure after safe cleanup; an unknown outcome is not success. No global migration of unrelated CLI result schemas.

### Doctor: read-only local diagnosis

`wiso-steuer doctor` performs no network, driver subprocess, browser launch, filesystem write, directory creation, lock cleanup, session parsing or login. In particular do not call the existing `load_state()`, `status()`, or Playwright sync context. Use distribution metadata and bounded read-only filesystem inspection. Determine the browser revision and full executable for the tested Playwright build/platform using a small version-gated adapter over the installed manifest and observed registry layout; no arbitrary script parsing, browser glob fallback or guessed revision. The internal layout is not a public contract; unknown schema/platform/version fails closed as unsupported. Confirm its results against the official installer/driver outside doctor on each supported combination. Honor validated absolute browser overrides and supported OS/XDG cache paths; reject relative, ambiguous, aliased or unsafe paths. The special package-local Playwright cache mode (`PLAYWRIGHT_BROWSERS_PATH=0`) is out of the initial supported scope. Do not follow unverified session symlinks or change the legacy session-root selection/migrate state before D04.

Result shape:

```json
{
  "ok": false,
  "status": "setup_required",
  "platform": {"os": "darwin", "arch": "arm64"},
  "versions": {"package": "0.1.0", "python": "3.14.0", "playwright": null, "mcp": "2.0.0"},
  "browser_revision": null,
  "checks": {
    "runtime": "ok",
    "playwright": "missing",
    "browser_root": "ok",
    "chromium": "not_checked",
    "session_root": "ok",
    "session_state": "missing",
    "launch": "not_checked",
    "live_session": "not_checked"
  }
}
```

Values are synthetic illustrations, not observed versions. Version strings and browser revision may be null if unavailable. Each check is `ok`, `missing`, `unsupported`, `error` or `not_checked`. Runtime includes the package, Python/platform and required installed dependencies other than the separately checked Playwright; inspect available metadata without importing the SDK. Missing Python packages require a corrected installation; missing browser binaries require setup. An absent session root is acceptable only if its configured location and existing parent are safe; absence of a session is not an installation failure. Session state means local presence, not contents, valid credentials or current case. Check permissions without mutation; do not promise successful future writes. Aggregate precedence: error, unsupported, setup_required for missing install prerequisites, otherwise ok. An essential unchecked prerequisite without a known missing cause is unsupported. `ok` is true exactly when status is ok; launch and live session always not_checked. A missing dependency has status setup_required even if its dependent checks are not_checked.

### Setup: explicit browser provisioning

`wiso-steuer setup` is a local administrative command, never an MCP tool. If the matching full Chromium and required companion artifacts are present, skip the installer and run the bounded smoke below. A missing browser needs explicit local terminal consent before download; without consent or a terminal, fail with `consent_required`. Test noninteractive denial; no public silent-consent flag. Use the same installed interpreter and validated cache configuration as login: invoke `sys.executable -m playwright install --no-shell chromium` as an argument list, with `PLAYWRIGHT_SKIP_BROWSER_GC=1` in the installer child environment. The full Chromium is required for headed login; the headless shell alone is insufficient.[^browser] Verify these installer options on the selected Playwright version before use. Do not use PATH's unrelated Playwright, shell, sudo, --with-deps, forced reinstall, uninstall, cache-wide cleanup, unreviewed download hosts or executable overrides. Fail closed on ambiguous paths, conflicting setup writers, unsupported layout or corrupt existing installation; no automatic deletion/repair. Bound installer execution and capture only redacted categorized failures.

Recheck the expected full executable, then smoke-test it via the official driver in a temporary isolated headless Chromium context using the full Chromium channel, on a blank local page, with external network blocked. Dispose only of resources created by this invocation. This proves local headless launch, not headed login or SSO. A failed smoke is a failure even after a successful download. Repeat on a valid cache with no installer/download and no session mutation. Success shape: `{"ok":true,"status":"ready","browser_revision":"<revision>","installed":false,"launch":"ok"}`; installed is true only when this invocation successfully provisioned the previously missing browser. Ready refers to browser setup only.

### Login: foreground and background

Foreground login is an explicitly authorized local action. Missing dependency/browser yields a structured failure with setup guidance; no implicit download or credential prompt outside the visible Buhl browser. T04 uses fake browser and persistence boundaries; no real SSO or durable real credentials before separately approved D03/D04 and applicable R06/R07/R10 gates. Deny live access when those conditions are absent. Do not make a developer flag a production bypass.

Retain the visible dedicated profile, user-controlled SSO and 2FA, bounded timeout and success only after confirmed authentication and secure persistence. Map failures without exposing Playwright exception text. Return `{"logged_in":true,"has_session_id":false}` on successful persistence (has_session_id reflects the actual captured state); omit identity prefix and user agent for privacy. This is local authentication capture, not a promise of current server validity. Existing state must not be overwritten on failed/ambiguous authentication. Persistence, profile protection and migration remain D04 work; T04 cannot declare them verified.

T05 adds `wiso-steuer login --background` after explicit local terminal authorization and preflight. Use the same installed interpreter, no injected source path/PYTHONPATH, shell or inherited MCP stdout; isolate the child's nonsecret status channel and bound redacted diagnostics. An authorized parent starts one worker with a private one-shot IPC capability; the internal worker is not an alternate public login path. A single cross-process attempt is allowed; concurrent/ambiguous attempts fail closed or report the verified existing attempt. Do not force-kill or silently remove unrelated locks. Persist only bounded, nonsecret status (attempt identifier, observed phase, start/deadline and last transition time, worker identity with process-start evidence while active, optional stable error kind) atomically in an owner-only location; no secrets or raw paths. A missing/malformed record, dead worker before a confirmed terminal record, stale identity or uncertain completion cannot report authenticated. An authenticated terminal record survives normal worker exit; PID alone is not proof of identity. Polling is read-only and does not clean up state. Retain one latest terminal result until a separately authorized new attempt; no unbounded history.

| Attempt status | Meaning |
| --- | --- |
| started | Worker spawn confirmed, browser not yet observed. |
| login_in_progress | Child confirmed visible browser launch and is awaiting SSO. |
| authenticated | Child confirmed authentication and secure persistence for this attempt. |
| failed | Observed failure or uncertain terminal outcome; include error envelope. |

Background start returns `{"status":"started","attempt_id":"<opaque-id>"}`, or the verified existing attempt's status; no `browser_opened` claim merely from Popen. Subsequent phase reports use the same attempt_id. New local status is independent of older cached sessions. Setup, foreground login errors and failed attempts share the following error kinds (only applicable kinds are emitted by each operation):

`dependency_missing`, `browser_missing`, `unsupported_environment`, `unsafe_path`, `permission_denied`, `consent_required`, `setup_failed`, `browser_launch_failed`, `login_timeout`, `cancelled`, `session_conflict`, `persistence_failed`, `local_login_required`, `live_access_disabled`, `worker_failed`, `internal_error`.

Use `session_conflict` for conflicting login/profile access (retain existing backend meaning). Setup-required guidance is represented by dependency_missing/browser_missing; no attempt is spawned. Do not classify a partial failure as success. Unknown exceptions at the CLI/MCP boundary map to a redacted internal_error, not a raw trace.

### MCP: compatibility and protocol

Retain `wiso-steuer-mcp` and local stdio. Keep `initiate_login(timeout_s=300)` discoverable; until independent local authorization is established it reports an already-authorized attempt or returns `local_login_required` with local CLI guidance, rather than autonomously opening a browser. This deliberate safety change replaces the misleading `browser_opened`/cooldown behavior. Do not expose setup, process, arbitrary path or approval tools. `session_status()` retains `logged_in`, `valid`, `login_in_progress`, `has_editor_session` and `active_declaration` for compatibility (active_declaration null when not authorized); add `login_attempt` (null or the bounded attempt result), `validity` (not_checked, valid, invalid, error). Local credential presence does not prove live validity; valid is false unless the approved backend check succeeded. Do not return identity prefix, user agent or private paths. `wiso-steuer status` uses the same result. Live validity checks, actual session state and backend reads are gated by D03/D04 and R08; never call WISO merely to poll a worker. P0/P0+ use isolated synthetic status in tests; normal calls before the real-state gates return neutral state (logged_in/valid/has_editor_session false, active_declaration null, validity not_checked), without reading legacy credentials. An authorized attempt's status is separate from cached session state.

Use public MCP v2 client/transport interfaces, not the private tool registry. Test installed stdio using legacy initialize and the SDK's modern connection mode; SDK v2 distinguishes the two eras.[^migration][^stdio] Check exact tool names and schemas for the claimed profile, one harmless offline call (`session_status` in an empty synthetic home), stdout framing, bounded close/EOF, and zero unexpected network or browser access. Preserve application error envelopes as structured tool results; protocol-invalid requests use SDK errors. No custom RPC, remote transport or alternate SDK. SDK tracing is enabled by default but has no exporter without configuration.[^migration] Do not configure exporters or allow inherited instrumentation to expose data; verify absence of sensitive tracing and unexpected egress in the installed process.

## Consequences and confirmation

The safety changes intentionally alter legacy login-status values, suppress identifying fields and require local action for a background login. Update user/skill instructions only with verified implementation evidence, in German. Retain current runtime caveats until technical gates pass. No automatic repair, migration or write capability is authorized by this decision.

T04: failing tests first for doctor on absent/populated homes, supported/unknown manifest, missing/mismatched browser, path/permission errors, setup consent/repeat/failure, safe redaction and fake foreground login success/failure; inspect filesystem and intercept network/process actions. Test actual installer plus isolated headless launch separately. T05: synthetic child start, launch/failure, timeout/cancel, process exit/stale record/concurrent attempt, old-session mismatch, exact legacy/current stdio handshake/discovery, schema and safe call. No real Buhl access. Verify actual JSON/exit outputs and compatibility changes on the installed artifacts. Full state protection and real read-only claims require T07/T08 and their cumulative gates. No test in this ADR is claimed to pass.

[^browser]: [Playwright browser provisioning](https://playwright.dev/python/docs/browsers).
[^migration]: [MCP SDK v2 migration and connection modes](https://py.sdk.modelcontextprotocol.io/v2/migration/).
[^stdio]: [MCP client transports](https://py.sdk.modelcontextprotocol.io/v2/client/transports/).
