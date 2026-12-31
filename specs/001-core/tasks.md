---
type: Task Backlog
status: draft
title: Implementation backlog
description: Ordered thin slices, gates and decision candidates.
tags:
- planning
---

# Implementation backlog

Status: governance baseline merged; package-resolution evidence and implementation tasks remain open. See the [core router](index.md). Select relevant acceptance criteria before implementation. The acceptance column identifies evidence or gate subsets; design and partial checks never count as full acceptance. Record which checks ran, which remain open, and cumulative gate results before enabling a capability. No production authorization. Preserve planning IDs. Work items below are backlog entries, not claims that detailed task documents exist. Their prerequisite IDs express planned dependencies only; actual decisions, implementation and evidence require separate verification.

| ID | Deliverable | Acceptance | Prerequisites |
| --- | --- | --- | --- |
| T01 | Review and formally adopt native governance/spec, evidence, navigation and D07/D08 scope | A15,A16 (design only); explicit canonical adoption evidence, not executable gate completion | Owner review and approval |
| T02 | Define installation and local interface contracts; investigate installed package/SDK/uv | Design: reviewed D01/D02 and test plan for A01–A05,A08,A12,A14,A15. Resolution: actual candidate evidence from T03 spike; both required before T04 | T01; D01,D02 design approval before T03 spike |
| T03 | Bounded packaging spike, then minimum dev foundation: target lock, baseline tests/coverage, isolated tests, change-aware CI and REUSE after attribution review | Spike: separately identify baseline and proposed manifest resolution/build evidence for T02. Foundation: A05/A12 subsets; A13/A16 engineering gates, release checks deferred | T01 governance adoption; D01,D02,D07,D08 accepted; separately approved bounded spike only before executable foundation; close T02 resolution gate before foundation completion |
| T04 | P0 installed CLI slice: shared pre-production denial boundary, explicit browser setup, doctor, synthetic login failures, docs | A01 CLI install subset; A02,A03; A04 foreground synthetic subset; A08 shared CLI/MCP denial subset (minimal installed denial tests); applicable A12,A14,A15 | T02 design and resolution gates, T03 foundation; D01,D02 |
| T05 | P0+ installed stdio smoke, MCP denial boundary and synthetic background login status | A01 protocol subset; A04 background synthetic subset; A08 protocol/denial subset; applicable A12 | T04; public real worker stays disabled until D04/T07 and applicable live gates |
| T06 | API, license/contract, host and case/year contract investigation; approved live checks only | A06/A14 contract evidence and applicable scoped synthetic/approved probes | T01; D03 before any live call; applicable offline safeguards and separate bounded verification approval before live probes |
| T07 | P1 safe session/path/credential, worker identity/locking and recovery tests | A07,A09 filesystem/state subsets; A04 state/worker protection subset; applicable A12 | T03,T04; D04 |
| T08 | P1+ shared CLI/MCP default-deny policy, verified local read-only profile, minimized output and supported platform checks | Cumulative applicable offline A01–A09,A12–A16 plus A10 denial gate before scoped real-data verification; separately approved live A04/A06/A14 evidence before normal read-only use | T05,T06,T07; D03,D04 |
| T09 | P2 optional authenticated non-root remote read-only MCP | A11,A13,A14,A15,A16 | T08; D05 |
| T10 | P3 optional approved recovery-verifiable writes and receipts | A09,A10 both gates; applicable A12–A16 | T08; T09 if remote; D06 |
| T11 | P4 cross-year comparisons and focused tax workflows | Applicable A06,A08,A09,A14,A15; A10 denial gate, write-enablement only if writes in scope | T08; T10 only for writes |
| T12 | Release readiness for actually delivered scope | All applicable A-IDs | Scope gates and owner decision |

Sequence: formally adopt the Constitution, development workflow, core specification, acceptance criteria and architecture target; accept the repository-role decision and confirm the applicable roles. Each canonical governance record must record explicit approval of the reviewed revision and remove stale proposal wording on adoption; router labels must not duplicate lifecycle status. Governance adoption and accepted D01,D02,D07,D08 permit only the separately scoped, approved isolated T03 packaging investigation before the executable foundation. Close the T02 resolution gate with actual evidence, complete and verify T03 foundation, then begin T04 product implementation. Adoption of requirements or gates is not evidence that they pass. Keep the backlog a living plan. ADR merge alone is not T02 completion; an unresolved or incompatible target graph blocks T04. A baseline lock is not target evidence. Candidate artifacts are isolated experiments, not production distributions.

P0/P0+ prove installability, not safe production operation. Their shared default-deny gate must already block all WISO-dependent operations and legacy credential access; T08 establishes verified read-only permissions, not the initial safety boundary. P1/P1+ are prerequisites for real personal tax data; approved isolated anonymous/synthetic probes do not authorize personal-data access. A04 real SSO and A06/A14 live verification are separately scoped verification steps after applicable offline contract/risk, host/operation, state, recovery and denial evidence, only when D03/D04 and the applicable authorization requirements hold. Independently approve the bounded target, scope, known effects, data boundary and stop conditions under R06; no unknown operation, out-of-scope personal data or pre-production bypass. Normal live use additionally requires verified live evidence. Normal real-data read-only use requires the cumulative gates including relevant live evidence; passing those steps does not enable writes. P2/P3 optional; lack of independently verified recovery can permanently block writes without blocking read-only work.

## Prioritized defect investigation within T06

Investigate the reported legacy-editor discovery failure as a prerequisite to the affected verified read-only capability, not as a new installation task or evidence of live support. The historical client scans direct script references and recognizes a narrow set of configuration patterns; it suppresses individual bundle-fetch errors and has year-specific cache keys alongside generic fallback and rehydration behavior. The exact deployed version and root cause of the reported failure are unverified. Keep the current packaging and local interface gates unchanged.

- Start with read-only source/upstream review. Characterize tax/product-year routing, asset discovery, bounded parsing, redirect/origin policy, cache identity and state transitions. Treat legacy bootstrap or handshake differences as hypotheses, not established requirements.
- After the isolated engineering environment and shared deny boundary are verified, reproduce each hypothesis with synthetic HTML/JS and mock transport. Cover EST 2022–2025 (product years 2023–2026), current-year regression, special tax-type routing, malformed/unknown versions, missing assets, ambiguous matches, foreign redirects, year/cache drift, and redacted categorized failures. For purely local/synthetic failure paths, prove no unintended case/state change; if the active state is uncertain, deny affected operations until the reviewed recovery procedure establishes it. Do not silently restore, migrate or overwrite durable state. Use no real secrets or case data.
- Prefer the smallest evidence-supported correction. No hardcoded app secrets, new plaintext persistence, global cross-year override as a discovery fallback, arbitrary script execution, raw response-body logging, or implicit authentication. Any new origin, bootstrap operation or state/credential contract must be reviewed under R06/R07/R08/R09/R10 and the applicable decisions. Opening a declaration and any bootstrap/handshake are not assumed read-only; determine their effects before classifying or authorizing them. Synthetic results cannot establish live compatibility.
- If live evidence is still necessary, require the API-access and state-protection decisions, applicable offline host/effect/recovery/denial gates and independent bounded operator approval before any WISO request; stop on unknown effects. Verify only the approved scope. No write enablement or real case access follows from a discovery fix.
- Use an isolated, reviewed spike and then a narrow fix PR with failing/passing regression evidence, applicable A06/A08/A12/A14 checks, reviewed base/head and separate merge approval. The later cross-year workflow depends on the verified capability; do not broaden supported years based on routing alone.

### Separate response-size defect within T08

Track the reported stdio failure for an oversized document-list response independently of editor discovery. The observed transport limit is not an approved application limit or proof of a server-side cause. After T03/T04/T05 and the applicable T08 prerequisites, use synthetic documents and installed stdio tests to reproduce the frame failure, then verify bounded default projections, pagination/continuation, explicit limits and stable recoverable errors without leaking document content. Derive reviewed byte/item budgets and validate multibyte payloads and boundary sizes; a large response must not terminate the connection, silently truncate data or bypass R08/R09/R12. No real document data or WISO calls for this work before the applicable gates. Record applicable A08/A09/A12 evidence independently from the T06 fix.

## Decision candidates

The IDs below identify planning entries, not proof of existing ADR documents or accepted decisions. Use the [decision router](../../docs/adr/index.md) to find existing records. Create and link an individual MADR from its planning entry when needed, retaining its planning ID. The record is the canonical source of lifecycle status and approval evidence; do not maintain a separate status in the backlog. A candidate or draft does not authorize implementation.

| ID | Question and options | Confirmation |
| --- | --- | --- |
| [D01](../../docs/adr/d01-installation-and-dependencies.md) | Standard install includes login dependencies; choose direct Playwright dependency or equivalent standard provisioning, auth-extra compatibility, verified constraints vs artifact pins, independent skill distribution | A01,A02,A05; before T04 |
| [D02](../../docs/adr/d02-local-interface-contracts.md) | Required setup/doctor/login/child status contracts: choose JSON/exit schema, compatible mapping and child status mechanism | A02,A03,A04,A08; before T04/T05 |
| D03 | Official API if available, bounded undocumented adapter or no live access; contractual and security risk | A06,A08,A14; before live |
| D04 | Credential store, authenticated state, short-lived vs protected browser profile; migration | A07,A12; before durable real state |
| D05 | Local-only vs explicit remote single-user transport/deployment | A11; before T09 |
| D06 | Independently approved recovery-backed plan vs permanently disabled writes/manual WISO | A09,A10; before T10 |
| [D07](../../docs/adr/d07-repository-roles.md) | Portable repository roles and manual upstream integration are fixed constraints; choose explicit role configuration or confirmed default-branch role, with ambiguous targets refused | A16; T01 governance review |
| [D08](../../docs/adr/d08-engineering-toolchain.md) | Minimal pinned Python, docs, REUSE and CI tools; review evidence and licenses before adoption | A12,A13,A15; before T03 |

