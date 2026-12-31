---
type: Architecture Decision
status: accepted
title: D07 — Portable repository roles
description: Explicit integration target and upstream mirror boundaries without repository-specific defaults.
tags:
- architecture
- governance
---

# D07 — Portable repository roles

Explicit design approval: 2026-12-31, reviewed revision `19a33bc01bf3273226aab1fe1c11be6edd26e1ba`. R06, R13, R16; A06, A13, A16; P16, P18. The [development workflow](../../CONTRIBUTING.md) remains the canonical repository policy.

## Context and options

The project may be developed in the original repository or in a fork with an optional upstream mirror. The default branch, Git remote names and upstream relationships alone do not establish authorization to change refs. Consider:

- Fixed branch/remote names or automatic inference from GitHub fork/default-branch metadata.
- Mandatory repository-specific role configuration even for a manually confirmed target.
- Explicit repository-scoped configuration or operator-confirmed role assignment, with a confirmed default-branch fallback and rejection of ambiguity.

The first option is unsafe and non-portable. The second introduces configuration and migration overhead without a demonstrated need for manual work. The third preserves current workflow and supports automation when its prerequisites are verified.

## Decision

Choose explicit role resolution as defined in the development workflow. Treat repository identity, integration target, optional mirror and upstream source as distinct roles; a mirror is never an integration target. Trusted repository-scoped configuration independent of the proposed tree, or independently confirmed current operator instruction, may establish roles. Proposed configuration edits cannot authorize their own role assignments or change the trusted integration/mirror roles. Use the reported default branch only when its integration role is confirmed, not merely because it is the default. Missing, stale or conflicting role evidence blocks ref-changing work until resolved; do not silently override configuration, infer roles from familiar names or add a new configuration format before it is needed.

Resolve roles before creating or modifying refs. Verify repository identity, target ref and expected revision; review actual base/head and recheck both immediately before integration. Bind the reviewed base and approved head to the integration operation; if the merge API only binds the head, independently control the integration path to prevent concurrent base changes, or stop if that cannot be established. A preflight read alone is not atomic base protection. Renew review after any change to the target, role assignment or reviewed revisions. A verified role identifies a destination, not permission to merge, publish, rewrite history or synchronize upstream. Preserve the mirror and imported history during topic work. Separate manual upstream synchronization requires its own explicit authorization and review. Keep explicit operator approval and the independent review/evidence requirements in the development workflow and [engineering toolchain (D08)](d08-engineering-toolchain.md).

CI may read a verified integration role for check selection and evidence; it never mutates refs or auto-integrates upstream. Ambiguous role or incomplete history requires conservative checks or a blocked gate as applicable. Until independently enforced protection is verified, use the trusted manual review and approval path from the engineering toolchain; do not claim a green job or default branch provides enforcement.

## Consequences and confirmation

No mandatory new configuration, Git wrapper, integration service or branch-name convention beyond the existing scoped topic profile. If automation later needs persistent role configuration, implement only the minimal reviewed repository-scoped input and test its failure cases.

Static design review at integration revision `739181acbd66374edc83169f57fe146a9faab6f0`: the integration target is confirmed by the previously authorized merges; repository metadata agrees with that role. The optional mirror matches its upstream source. Available branch metadata reported neither branch protected and no required status checks; the repository ruleset list was empty. The branch-rules endpoint was unavailable, so effective inherited rules and independent enforcement were not established. These observations are repository-specific evidence, not portable defaults.

Verify original/fork layouts, arbitrary role names, renamed default branch, absent/conflicting/stale assignments, candidate-controlled role configuration changes, wrong repository, stale base/head and attempted mirror mutation using synthetic Git/repository fixtures before claiming A16 implementation evidence. Check head/base drift and required-check identity under A13. No automated role checks or protection changes are introduced by this record. Acceptance records the role decision only; governance adoption and technical verification remain separate.
