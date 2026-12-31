---
type: Architecture
status: accepted
title: Architecture overview
description: Tailored arc42 views, boundaries and quality scenarios.
tags:
- architecture
- security
---

# Architecture overview

Explicit approval: 2026-12-31, reviewed revision `19a33bc01bf3273226aab1fe1c11be6edd26e1ba`. Accepted architecture target; current view from static baseline review, not runtime verification. For requirements and acceptance use the [specification router](../../specs/index.md); for decisions use the [ADR router](../adr/index.md).

## Context and current building blocks

WISO Steuer Web calculates and stores returns. The client and runtime skill prepare and navigate drafts; the user authenticates and submits manually in WISO. No binding submission capability is intended.

```text
Runtime skill / user -> MCP or Typer CLI -> parser / field guardrails
                                      -> REST client -> WISO Web
                                      -> session + Playwright -> Buhl SSO/2FA
                                      -> local receipt / preview files
```

The diagram is logical: not every existing call passes through guardrails. See historical baseline and gaps in the specification. CLI and MCP share client/session behavior; preserve this reuse. Existing SDKs and mock transport are useful seams.

## Target and evolution

```text
Runtime skill / client / operator
    -> CLI / local stdio MCP [untrusted input boundary]
    -> shared default-deny operation policy and verified case context
    -> existing parser / guardrails / REST adapter -> allowed WISO origins
    -> protected session + explicit browser/admin setup
    -> authorized file references / non-clobber export
```

Logical capabilities and trust boundaries, not a mandate for new modules or a database. Define narrow ports only when a tested slice needs them. Untrusted tool/receipt content never authorizes operations; an agent cannot approve its own writes. Backend reads can have side effects. Both CLI and MCP enforce the shared pre-production denial boundary from the first installed slice, before any WISO-dependent call (including anonymous calls), legacy credential access or persistent tax/session mutation. Only after applicable offline and independently approved scoped live verification may the verified read-only profile permit observations; a case plan cannot authorize account agreements. Controlled data writes remain disabled until recovery and approval are verified. Optional remote transport adds independent client authentication only after local verification; never expose Buhl credentials. Runtime skill does not load development governance. Development and ordinary CI never access real tax data.

## Quality scenarios

| ID | Trigger | Observable response / acceptance |
| --- | --- | --- |
| Q01 | Fresh supported no-checkout environment | Installed CLI and protocol work; offline diagnosis, A01/A03 |
| Q02 | Repeated compatible setup | Zero new downloads and session changes, A02 |
| Q03 | Missing browser or failed child process | Controlled redacted error, no false success, A04 |
| Q04 | Concurrent writer, case drift, stale approval or alternate entry point | Zero unauthorized writes or account agreement acceptance, A07/A08/A10 |
| Q05 | Foreign redirect, unsafe path, injected content | Zero unauthorized secret/file transfer, A06/A09 |
| Q06 | Offline tests / controlled CI network phase / prose-only diff | Offline tests deny unexpected egress and real-state access, including subprocesses; separately approved isolated provisioning/advisory/update phases use reviewed destinations and no real data; prose-only changes do not install the application or run its Python matrix; A12/A13 |
| Q07 | Unknown backend/year/version | Affected live operation refused; no false support claim, A06/A14 |

## Risks and cross-cutting constraints

Undocumented API, credential/browser persistence, generic write calls, arbitrary paths and recovery uncertainty are open production risks. A green packaging test does not mitigate them. Keep side-effect and compatibility evidence per scope; fail closed on ambiguous state. No runtime telemetry; diagnostics are redacted; stdout reserved for MCP frames. Supply-chain review covers Python, Chromium and CI tools. Current vs target distinctions are historical/desired, not a second live status list. Record consequential decisions using MADR only as needed.
