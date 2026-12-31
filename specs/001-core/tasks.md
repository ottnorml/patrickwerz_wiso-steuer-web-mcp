---
type: Task Backlog
title: Implementation backlog
description: Ordered thin slices, gates and decision candidates.
tags:
- planning
---

# Implementation backlog

Status: T01 proposed; all implementation tasks open. See the [core router](index.md). Select relevant acceptance criteria before implementation; full gates apply only to the claimed scope. No production authorization. Preserve IDs from the initial draft.

| ID | Deliverable | Acceptance | Prerequisites |
| --- | --- | --- | --- |
| T01 | Review native governance/spec, evidence, navigation and D07/D08 scope | A15,A16 (design only) | Owner review |
| T02 | Investigate installed package/SDK/uv; define setup, doctor, login/stdio contracts and error/exit compatibility | A01,A02,A03,A04,A05,A12,A14,A15 | T01; D01,D02 before implementation |
| T03 | Minimum dev foundation: lock, baseline tests/coverage, isolated tests, change-aware CI and REUSE after attribution review | A05,A12,A13,A16 | T01; D08; relevant T02 evidence |
| T04 | P0 installed CLI slice: explicit browser setup, doctor, synthetic login failures, docs | A01,A02,A03,A04,A12,A14,A15 (offline/installation) | T02,T03; D01,D02 |
| T05 | P0+ installed stdio smoke and accurate background login status | A04,A08,A12 (synthetic) | T04 |
| T06 | API, license/contract, host and case/year contract investigation; approved live checks only | A06,A14 | T01; D03 before live calls |
| T07 | P1 safe session/path/credential and locking, recovery tests | A07,A09,A12 | T03,T04; D04 |
| T08 | P1+ verified local read-only profile with minimized output and real supported platform checks | A04,A06,A07,A08,A09,A12,A13,A14,A15,A16 | T05,T06,T07; D03,D04 |
| T09 | P2 optional authenticated non-root remote read-only MCP | A11,A13,A14,A15,A16 | T08; D05 |
| T10 | P3 optional approved recovery-verifiable writes and receipts | A09,A10,A12,A13,A14,A15,A16 | T08; T09 if remote; D06 |
| T11 | P4 cross-year comparisons and focused tax workflows | A06,A08,A09,A10,A14,A15 | T08; T10 only for writes |
| T12 | Release readiness for actually delivered scope | All applicable A-IDs | Scope gates and owner decision |

P0/P0+ prove installability, not safe production operation. P1/P1+ are prerequisites for real personal tax data. P2/P3 optional; lack of independently verified recovery can permanently block writes without blocking read-only work.

## Decision candidates

No candidate is an accepted ADR. Use the [decision router](../../docs/adr/index.md) and create a MADR only when needed. Proposed directions do not authorize execution.

| ID | Question and options | Confirmation |
| --- | --- | --- |
| D01 | Regular Playwright vs retained auth extra; explicit provisioning, verified constraints vs artifact pins, independent skill distribution | A01,A02,A05; before T04 |
| D02 | Structured doctor/setup/login/child status, JSON and exit compatibility vs docs-only fix | A02,A03,A04,A08; before T04/T05 |
| D03 | Official API if available, bounded undocumented adapter or no live access; contractual and security risk | A06,A08,A14; before live |
| D04 | Credential store, authenticated state, short-lived vs protected browser profile; migration | A07,A12; before durable real state |
| D05 | Local-only vs explicit remote single-user transport/deployment | A11; before T09 |
| D06 | Independently approved recovery-backed plan vs permanently disabled writes/manual WISO | A09,A10; before T10 |
| D07 | Portable repository roles and no automated upstream integration vs hardcoded trunk; local mirror configuration separate | A16; T01 governance review |
| D08 | Minimal pinned Python, docs, REUSE and CI tools; review evidence and licenses before adoption | A12,A13,A15; before T03 |

## Proposed interface boundary (D02 input)

Existing entry points remain. Planned `doctor` returns redacted local diagnostic status without side effects; `setup` exits successfully only after required browser checks; `login` succeeds only after confirmed persistence. Background status distinguishes started, in progress, authenticated, failed and setup required. Exact JSON keys, exit codes and backward mapping are open. No user instructions for unimplemented commands.
