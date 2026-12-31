---
type: Project Constitution
status: accepted
title: Project Constitution
description: Development and safety principles for WISO Steuer MCP.
tags:
- governance
---

# Constitution

Explicit approval: 2026-12-31, reviewed revision `19a33bc01bf3273226aab1fe1c11be6edd26e1ba`. This Constitution governs the requirements, acceptance criteria, development workflow and architecture decisions. Lower-level records refine these rules; they do not override them. Stop on unresolved conflicts. A scoped ADR and explicit owner approval may document an exception only within the adopted normative policy. No ordinary exception may waive verified recovery, independent consent, secret/data protection, fail-closed boundaries or applicable live-access gates. Changes to normative policy require a separately reviewed explicit amendment and owner approval; neither an amendment nor an exception may authorize binding tax submission.

| ID | Principle |
| --- | --- |
| P01 | Protect data before convenience. Destructive operations require an independently recoverable, verified full backup and explicit approval. Reversible maintenance mutations require prior verified recovery records and separate consent. |
| P02 | Fail closed on ambiguous identity, paths, unsupported contracts, concurrent writers, incomplete recovery or unresolved state. |
| P03 | Least privilege; no routine root, forced kills, unattended reboot or unsolicited remote exposure. |
| P04 | Secrets MUST NOT enter logs, arguments, repo fixtures, telemetry or plaintext backup intermediates. Use established authenticated encryption or a verified credential store with equivalent protection. |
| P05 | KISS, YAGNI, DRY and idiomatic SOLID. Reuse existing capabilities; keep one canonical rule, concise documents and task-relevant context. |
| P06 | SDD: specify observable behavior, constraints, acceptance and uncertainties first. Derive changes from observed implementation, needs and risks; preserve useful capabilities and supported interfaces. |
| P07 | TDD: failing test, minimal implementation, refactor; record real evidence. Apply IDD and ATDD at application boundaries. |
| P08 | Docs-as-Code, OKF v0.3 and Diátaxis; use domain routers for discovery, preserve provenance and validate practical guidance and generated references. Keep development context distinct from runtime skill context. |
| P09 | Adapt 12-Factor: explicit dependencies and configuration, separate build/run, disposable processes, protected durable state, redacted logs and explicit admin actions. |
| P10 | Prefer official interfaces. Undocumented WISO interfaces require reviewed scope, contractual risk and offline compatibility/safety evidence before separately approved bounded live verification; normal live use additionally requires the applicable verified live compatibility and safety gates. No direct database access or bypass of authentication. |
| P11 | Portable contracts, XDG-aware paths, platform adapters only as needed; test actual platform behavior before claiming support. |
| P12 | Recovery and resume preserve originals and never silently overwrite current data. |
| P13 | Prefer independently readable recovery material; document fidelity limits and refuse mutations lacking required recovery evidence. |
| P14 | Idiomatic Python, reviewed and pinned quality tools; use existing SDKs before introducing infrastructure. Apply the relevant established style to any additional language. |
| P15 | No personal data or secrets in source control; no publication without explicit decision and license review. Preserve upstream attribution; adopt REUSE after verifying licensing. |
| P16 | Conventional Commits 1.0.0, Conventional Branch 1.1.0 (scoped project profile), atomic changes and explicit review. Resolve repository roles rather than hardcoding names. No automated upstream integration. |
| P17 | Curated Keep a Changelog 2.0.0 and SemVer 2.0.0 releases; do not invent versions, dates or evidence. |
| P18 | Risk-based DevSecOps and change-aware CI. Run only applicable tests, maintain recurring security checks independent of code changes, and fail closed on missing mandatory evidence. |
| P19 | Tailored arc42 views, measurable quality scenarios and MADR 4.0.0 decisions; maintain evidence and lifecycle without redundant records. |

Draft-only and tax-case integrity are specified in the product requirements, discoverable through [specifications](specs/index.md).
