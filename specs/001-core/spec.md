---
type: Specification
status: accepted
title: Core specification
description: Existing capabilities, gaps and normative target behavior.
tags:
- specification
- wiso
- mcp
sources:
- id: baseline
  resource: https://github.com/patrickwerz/wiso-steuer-web-mcp/tree/f524855a5c8a5168d2e487fe9d4444e446743c68
  title: Historical upstream source tree
- id: packaging
  resource: https://github.com/patrickwerz/wiso-steuer-web-mcp/blob/f524855a5c8a5168d2e487fe9d4444e446743c68/pyproject.toml
  title: Package metadata
- id: tests
  resource: https://github.com/patrickwerz/wiso-steuer-web-mcp/tree/f524855a5c8a5168d2e487fe9d4444e446743c68/tests
  title: Existing test suite
- id: cli
  resource: https://github.com/patrickwerz/wiso-steuer-web-mcp/blob/f524855a5c8a5168d2e487fe9d4444e446743c68/src/wiso_steuer_mcp/cli.py
  title: CLI entry points
- id: mcp
  resource: https://github.com/patrickwerz/wiso-steuer-web-mcp/blob/f524855a5c8a5168d2e487fe9d4444e446743c68/src/wiso_steuer_mcp/mcp_server.py
  title: MCP tools
- id: client
  resource: https://github.com/patrickwerz/wiso-steuer-web-mcp/blob/f524855a5c8a5168d2e487fe9d4444e446743c68/src/wiso_steuer_mcp/client.py
  title: REST client
- id: session
  resource: https://github.com/patrickwerz/wiso-steuer-web-mcp/blob/f524855a5c8a5168d2e487fe9d4444e446743c68/src/wiso_steuer_mcp/session.py
  title: Authentication and session persistence
- id: guardrails
  resource: https://github.com/patrickwerz/wiso-steuer-web-mcp/blob/f524855a5c8a5168d2e487fe9d4444e446743c68/src/wiso_steuer_mcp/guardrails.py
  title: Field guardrails
- id: skill
  resource: https://github.com/patrickwerz/wiso-steuer-web-mcp/blob/f524855a5c8a5168d2e487fe9d4444e446743c68/skill/wiso-steuer-assistant/SKILL.md
  title: Runtime skill
- id: license
  resource: https://github.com/patrickwerz/wiso-steuer-web-mcp/blob/f524855a5c8a5168d2e487fe9d4444e446743c68/LICENSE
  title: Upstream MIT license
---

# Core specification

Explicit approval: 2026-12-31, reviewed revision `19a33bc01bf3273226aab1fe1c11be6edd26e1ba`. Accepted normative design, not implementation or release approval. Navigate via the [core router](index.md). Apply the [constitution](../../CONSTITUTION.md).

## Current state and evidence

Historical baseline: `f524855a5c8a5168d2e487fe9d4444e446743c68`, package version 0.1.0, shared upstream/fork revision at the review. Evidence is static source inspection.[^baseline] A macOS ARM64/Python 3.14 installation failure was reported separately; it has not been independently reproduced. No executed tests, coverage, dependency resolution, real browser smoke or live API verification. Preserve this historical observation; derive current implementation status from code, tests and actual evidence rather than maintaining a parallel status list.

| Existing capability to retain | Observed gap | Requirements |
| --- | --- | --- |
| Hatchling package, Typer CLI, `wiso-steuer` and `wiso-steuer-mcp` entry points[^packaging][^cli] | Optional Playwright and separate browser download; launch errors lack a dedicated handler; background spawn can report premature success[^session] | R01–R05 |
| HTTPX REST client with runtime discovery, rotating state, mock transport and year routing[^client][^tests] | Undocumented API; unverified year/host contracts and implicit defaults[^cli][^mcp] | R06,R14 |
| Visible Buhl SSO/2FA, persistent JSON and dedicated profile[^session] | Plaintext credentials; non-atomic writes, shared active case, uncertain logout/locking[^session] | R04,R07 |
| 36 stdio MCP tools; declaration lifecycle, navigation/search, parsing, calculation, validation, VaSt, SteuerGPT and receipt/preview workflows[^mcp] | No real protocol test or enforced profile-wide authorization; generic actions and possible read side effects[^tests][^cli][^mcp][^skill] | R08–R10,R12 |
| Dry-run, overwrite checks, no known submission endpoints, anonymous sample cases[^guardrails][^mcp][^tests] | Caller-controlled guardrails, arbitrary file paths, incomplete recovery and static negative checks; declaration creation attempts account agreement acceptance and suppresses WisoError[^cli][^mcp][^client][^tests] | R09,R10,R12 |
| German runtime skill, mapping guide and staging schema[^skill][^baseline] | Wheel configuration excludes the skill; runtime instructions assume saving and editor changes are safe[^packaging][^skill] | R01,R08,R10,R15 |
| MIT license, README and 32 test functions[^license][^baseline][^tests] | No lockfile, CI, measured coverage or per-file licensing review in the baseline[^baseline][^tests] | R05,R12–R16 |

Declared dependencies at baseline: Python >=3.12; `httpx>=0.27`, `typer>=0.12`, `mcp>=2.0.0`; optional `auth` (`playwright>=1.44`) and `dev` (`pytest>=8.0`); build `hatchling` without a stated bound.[^packaging] Test functions: client 11, guardrails 4, MCP/CLI 8, parser 5, safety 4. Counts are not test results. Client uses `httpx.MockTransport`; MCP registry tests depend on private SDK internals. No dedicated installation, protocol or session suite.[^tests]

## Goal and scope

Evolve the existing local CLI, MCP server and independent runtime skill with minimal upstream-compatible changes. First deliver checkout-independent installation, explicit Chromium provisioning, offline diagnosis and controlled login failures in isolated fixtures; then establish a verified local read-only profile. Preserve useful public behavior unless a reviewed migration or safety correction requires a change. WISO remains responsible for tax calculations.

Optional later capabilities: single-user container/remote MCP and controlled mutations only after their gates. No automatic tax submission, tax engine, 2FA bypass, multi-tenant SaaS, mandatory remote service, automatic upstream synchronization or integration PR, runtime self-update, unrelated rewrite or speculative infrastructure. Live calls require approval; ordinary CI uses no real tax data.

## Requirements

### R01 — Checkout-independent installation

- MUST support CLI and MCP installation via `uvx`, `uv tool install` and a wheel from an explicit package/source reference without a checkout, manual venv or cwd dependency. Retain package name and entry points.
- Standard install provides the Python components needed for regular login. Review and specify optional-extra compatibility before implementation; do not download browser binaries at install, import, help or handshake.
- Document mutable development references versus reviewed immutable revisions; no embedded fork or branch assumptions. The runtime skill remains independently consumable without development docs. Resolve checkout-independent skill distribution as part of the reviewed packaging decision; do not assume inclusion in the wheel.

### R02 — Explicit browser setup

- `wiso-steuer setup` checks and provisions the Chromium version required by the actual Playwright environment on explicit operator request. Idempotent: no unnecessary downloads or state edits. Prefer official installation through the current interpreter, without shell, sudo or foreign sources.
- No Buhl login, unapproved download, replacement of unrelated profiles or tax mutation. Cancellation, permission/cache/network/version/partial-download/launch failures yield controlled errors; no success until required checks complete. Interactive login may offer explicit consent; noninteractive/agent paths cannot silently consent.

### R03 — Non-mutating diagnosis

- `wiso-steuer doctor` defaults to offline inspection of package/Python/Playwright versions, expected binary, configured paths, permissions and local session presence. No network, subprocess/browser start, directory creation, login or write; no private paths or secrets in normal output.
- Distinguish ok, missing, unsupported, error and not checked. Binary presence is not launch verification. Online checks require separate authorization under R06.

### R04 — Login and structured failures

- Visible dedicated browser, user completes SSO/2FA; no password arguments or bypass. Missing browser produces guidance, optional interactive consent, never implicit download on MCP/noninteractive invocation.
- Distinguish timeout, cancellation, launch, missing dependencies, profile conflicts and persistence failures. No raw sensitive traceback; success only after confirmed authentication and secure persistence. Background login preflights and reports observed progress/failure, not success from process spawn alone; bounded redacted child status.
- Preserve JSON/exit behavior where safe; define and review exact contracts and migration before changes. No remote browser start without local operator authorization.

### R05 — Packaging and dependencies

- Explicit runtime/build/optional/dev dependencies, pinned reviewed toolchain and versioned lock for development/CI. Separate build/run; test compatible SDK/Python/Playwright versions rather than inventing bounds.
- Verify actual uvx resolution separately; project lock does not pin consumer resolution. Review graph, provenance, licenses and changes; inventory build/browser and released artifacts with integrity data. No runtime self-update.
- Preserve distribution license/attribution, existing notices and public identity; REUSE adoption requires reviewed ownership/license mapping and verified lint, not blanket guessed attribution.

### R06 — Upstream, API and version boundaries

- Prefer official interfaces; require an approved API-access decision after API/contract/license/risk review before any live call. No claim of Buhl endorsement. Offline synthetic transports are allowed before approval. Bounded live verification is a distinct, independently approved stage: establish applicable offline contract, host/operation, state protection, recovery and denial evidence first; approve the exact verification target, scope, known effects, data boundary and stop conditions. Permit only the reviewed operation with the applicable R07/R08/R10 safeguards, never an unknown effect, out-of-scope personal data or a production test bypass. Normal live use requires the applicable verified live compatibility evidence as well as cumulative safety gates.
- Central host/operation allowlist; no credentials to foreign redirects/origins. Unknown contracts, versions or years block affected operations. Preserve compatibility of CLI, MCP schemas, config, state and skill except documented, reviewed safety changes.
- Baseline fallback product years 2020–2027 imply EST tax-year candidates 2019–2026; `FREIBETRAG`, `FSE`, `VA` use the same year.[^client] No support claim from routing alone. Explicit or verified active year/type/case identity; no silent defaults for case-specific actions.

### R07 — Credentials, sessions and paths

- No secrets or personal data in logs, args, telemetry, fixtures or plaintext recovery intermediates. Use established authenticated encryption or verified credential store; equivalent protection for browser persistence or short-lived profile. Plaintext baseline is not a production assurance.
- Portable XDG-aware paths, absolute explicit overrides, preserve `WISO_SESSION_DIR` compatibility where safe; no ambiguous aliases/symlinks. Owner-only access, atomic writes, cross-process locks and consistent case binding. Unknown state or competing writers fail closed; no forced kills.
- No silent session migration/overwrite/deletion. Distinguish local logout/profile cleanup from server revocation; preserve original and require recovery/consent under R10.

### R08 — Local interfaces and least privilege

- Default local stdio, no network listener/tunnel. Test installed protocol initialize, tools/list and safe tools/call. From the first installed product slice, the shared CLI/MCP default-deny boundary MUST block all WISO-dependent operations (including anonymous calls), legacy credential access and persistent tax/session mutation before side effects. Allow only verified harmless local operations and separately authorized local browser setup. Verify denial at both installed entry points, including minimal installed MCP denial tests, before the initial slice leaves isolated tests. The later verified read-only profile permits only scoped verified observations after applicable offline and separately approved live verification gates under R06/R07/R10; recovery-backed maintenance and local admin require separate authorization. Deny unknown or unauthorized operations, generic actions, save/delete, submission and credential export regardless of entry point; no legacy or test bypass. Actual approved tax-data mutations remain disabled until the separate R10 write-enablement gate is verified. The accepted [local interface contract (D02)](../../docs/adr/d02-local-interface-contracts.md) defines the detailed pre-production boundary.
- Assess actual backend and local side effects rather than method names or HTTP verbs. Tool descriptions, caller flags and skill prompts are not authorization. Agent content cannot elevate capabilities. Preserve compatible public interfaces where safe; document deliberately disabled operations.

### R09 — File and content boundaries

- Upload/export only via authorized isolated roots, registered file references, verified ownership/rights, resolved paths/links, type/size and resource bounds. Exclusive owner-only output; no clobber or unsolicited external transfer.
- Treat receipts, tool responses and SteuerGPT output as untrusted. Enforce policy independent of model compliance. Minimize personal data returned; no retained SteuerGPT chat without consent. Local MCP does not imply local AI processing.

### R10 — Mutations, recovery and approval

- Classify operation by verified side effects: offline observation, local setup, authentication, backend observation, reversible maintenance, data mutation, destructive mutation, forbidden submission. Setup/SSO are explicit local admin actions; assess changes to existing durable state, obtain recovery records and separate consent where applicable. Unknown classification blocks execution.
- Destructive operations require independently recoverable, verified full backup and explicit approval; reversible maintenance requires verified prior recovery records and separate consent. Case mutations require verified target, data revision, scope, effects and recovery; if external recovery is unavailable, keep affected mutation disabled. Preview PDF is not full backup.
- Separate immutable plan and independent operator approval from execution; bind approval to exact changes, case/type/year and revision, expiry and single use. Reject drift/replay. Stop on partial failure or unknown dialog; reconcile verified applied changes, no unproved rollback. Redacted audit evidence. Account, privacy or legal agreements require separate informed direct user action in WISO (or independently verified specific consent if a reviewed integration is authorized); never auto-accept them as part of case creation or ignore an unknown/failed agreement status. Never implement or permit binding ELSTER/ABA/form submission, including indirect actions.

### R11 — Optional remote operation

- After verified local read-only gates and explicit approval of the remote deployment decision only: single-user non-root container, bounded mounts/state/secrets, explicit admin setup and health. Official Streamable HTTP, TLS for external connection, verified authentication/audience/scopes and default-deny session-bound authorization; no public default or unapproved tunnel.
- Buhl login separately authorized locally; no Buhl credentials to MCP clients. Initially remote read-only. Add no database, web approval app or multi-tenant architecture without need and decision.

### R12 — Test strategy and isolation

- Retain 32 existing test functions or justified equivalent; characterize useful behavior, not unsafe behavior. TDD with real red/green evidence. Offline deterministic synthetic home and transport, block unexpected network and production state; isolated IPC/loopback only where needed.
- Add install, browser, session/locking, path, redaction, redirects, malformed responses, year/case routing, typed monetary/identifier and ambiguity tests. Exercise real wheel/uvx and MCP protocol; do not rely solely on private SDK registry. Measure coverage without invented target; targeted adversarial/fault tests protect safety invariants.
- Select required tests by change impact under R13; keep full small Python suite for affected code rather than speculative per-function selection.

### R13 — Quality, licensing and DevSecOps

- One reproducible local/CI check interface; branch-independent triggers, least privileges, pinned actions/tools, isolated untrusted PRs. Change detection accounts for additions, edits, deletions, renames, multiple groups and relevant dependencies; unknown/incomplete diff runs conservative applicable checks or blocks. Stable final gate distinguishes passed, not applicable, failed/cancelled/unknown. No Python matrix for prose-only edits; executable examples, schemas, skill or policy changes invoke relevant checks. CI selection itself is tested.
- Applicable gates: lock/build, tests, lint/types, SAST, SCA (runtime/build/dev), secrets, CI security, capability/malware/provenance/license review and REUSE. Recurring advisory checks independent of functional tests; daily security/weekly update discovery target or approved evidenced alternative. No automatic update/install/merge/upstream PR/sync. Required scan failures are not passes; relevant high/critical findings, exposed secrets or broken integrity/safety block release; narrowly scoped reviewed triage for eligible findings only.
- Review check/policy changes against trusted base, no self-authorizing gate changes; no private external scan uploads without consent. Verify release SBOM, integrity/provenance, licenses and platform evidence. Review and approve the minimum adequate toolchain before adoption.

### R14 — Verified compatibility

- Candidate macOS ARM64/Python 3.14 first, then macOS/Linux Python 3.12–3.14; Windows unconfirmed. Record actual OS/arch, uv, Python, SDK, browser and revision; separate install/protocol, browser and live SSO/API support. No untested tuple advertised as supported.
- Synthetic year routing/parser 2019–2026 first; real anonymous sample probes only separately approved with side effect/recovery boundary. Unknown live contract fails closed. Reassess evidence before release.

### R15 — Documentation and decisions

- Engineering English, user/tax guidance German; preserve domain identifiers and existing language interfaces. No duplicate bilingual docs. Use concise domain routers, not mandatory central traversal or direct task paths in generic entrypoints. Stable IDs and single canonical sources; distinguish existing requirements, acceptance criteria and records from backlog planning entries. Apply the document-reference convention in the [development workflow](../../CONTRIBUTING.md). OKF v0.3 metadata, source evidence, indexes/README pairs, link and semantic traceability validation; no conformance claim without validation.
- arc42 current/target views and quality scenarios; MADR decisions when needed with explicit approval. Development governance separate from self-contained runtime skill. Generate actual CLI/MCP references deterministically when introduced; distinguish plans from verified instructions; Diátaxis task guidance tested on installed artifact. User guidance MUST disclose current safety limitations without requiring development docs; avoid implying universal dry-run, harmless sample access or safe automatic save. Preserve evidence in tests/PRs, not redundant review docs.

### R16 — Repository, review and release

- Upstream-compatible, owner/remote/branch-independent code, docs and CI; resolve role configuration and confirmed integration target, preserve optional mirror and upstream history. No automatic upstream sync, integration PR or merge. No hidden repo-specific defaults. Scoped topic branches, English Conventional Commits and atomic changes; validate own introduced history, not imported historical commits.
- Review exact head/base, R/A/T references, applicable decisions, actual results and findings; explicit owner merge/release approval. Keep curated changelog/SemVer, no invented dates/tags; preserve MIT notices and verified SPDX mapping. No publication before license/security/compatibility/provenance review.

[^baseline]: [Historical upstream source tree](https://github.com/patrickwerz/wiso-steuer-web-mcp/tree/f524855a5c8a5168d2e487fe9d4444e446743c68).
[^packaging]: [Package metadata](https://github.com/patrickwerz/wiso-steuer-web-mcp/blob/f524855a5c8a5168d2e487fe9d4444e446743c68/pyproject.toml).
[^tests]: [Existing test suite](https://github.com/patrickwerz/wiso-steuer-web-mcp/tree/f524855a5c8a5168d2e487fe9d4444e446743c68/tests).
[^cli]: [CLI entry points](https://github.com/patrickwerz/wiso-steuer-web-mcp/blob/f524855a5c8a5168d2e487fe9d4444e446743c68/src/wiso_steuer_mcp/cli.py).
[^mcp]: [MCP tools](https://github.com/patrickwerz/wiso-steuer-web-mcp/blob/f524855a5c8a5168d2e487fe9d4444e446743c68/src/wiso_steuer_mcp/mcp_server.py).
[^client]: [REST client](https://github.com/patrickwerz/wiso-steuer-web-mcp/blob/f524855a5c8a5168d2e487fe9d4444e446743c68/src/wiso_steuer_mcp/client.py).
[^session]: [Authentication and session persistence](https://github.com/patrickwerz/wiso-steuer-web-mcp/blob/f524855a5c8a5168d2e487fe9d4444e446743c68/src/wiso_steuer_mcp/session.py).
[^guardrails]: [Field guardrails](https://github.com/patrickwerz/wiso-steuer-web-mcp/blob/f524855a5c8a5168d2e487fe9d4444e446743c68/src/wiso_steuer_mcp/guardrails.py).
[^skill]: [Runtime skill](https://github.com/patrickwerz/wiso-steuer-web-mcp/blob/f524855a5c8a5168d2e487fe9d4444e446743c68/skill/wiso-steuer-assistant/SKILL.md).
[^license]: [Upstream MIT license](https://github.com/patrickwerz/wiso-steuer-web-mcp/blob/f524855a5c8a5168d2e487fe9d4444e446743c68/LICENSE).
