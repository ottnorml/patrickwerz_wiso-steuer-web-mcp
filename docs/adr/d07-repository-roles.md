---
type: Architecture Decision
status: draft
title: D07 — Portable repository roles
description: Explicit integration target and upstream mirror boundaries without repository-specific defaults.
tags:
- architecture
- governance
---

# D07 — Portable repository roles

Approval pending. R06, R13, R16; A06, A13, A16; P16, P18. The [development workflow](../../CONTRIBUTING.md) remains the canonical repository policy.

## Context and options

The project may be developed in the original repository or in a fork with an optional upstream mirror. The default branch, Git remote names and upstream relationships alone do not establish authorization to change refs. Consider:

- Fixed branch/remote names or automatic inference from GitHub fork/default-branch metadata.
- Mandatory repository-specific role configuration even for a manually confirmed target.
- Explicit repository-scoped configuration or operator-confirmed role assignment, with a confirmed default-branch fallback and rejection of ambiguity.

The first option is unsafe and non-portable. The second introduces configuration and migration overhead without a demonstrated need for manual work. The third preserves current workflow and supports automation when its prerequisites are verified.

## Proposed decision

Choose explicit role resolution as defined in the development workflow. Treat repository identity, integration target, optional mirror and upstream source as distinct roles; a mirror is never an integration target. Explicit repository-scoped configuration or current operator instruction may establish roles. Use the reported default branch only when its integration role is confirmed, not merely because it is the default. Missing, stale or conflicting role evidence blocks ref-changing work until resolved; do not silently override configuration, infer roles from familiar names or add a new configuration format before it is needed.

Resolve roles before creating or modifying refs. Verify repository identity, target ref and expected revision; review the actual base/head and use the exact approved head for merge. Recheck after changes to the target, role assignment or reviewed revisions. A verified role identifies a destination, not permission to merge, publish, rewrite history or synchronize upstream. Preserve the mirror and imported history. Keep explicit operator approval and the independent review/evidence requirements in the development workflow and [engineering toolchain (D08)](d08-engineering-toolchain.md).

CI may read a verified integration role for check selection and evidence; it never mutates refs or auto-integrates upstream. Ambiguous role or incomplete history requires conservative checks or a blocked gate as applicable. Until independently enforced protection is verified, use the trusted manual review and approval path from the engineering toolchain; do not claim a green job or default branch provides enforcement.

## Consequences and confirmation

No mandatory new configuration, Git wrapper, integration service or branch-name convention beyond the existing scoped topic profile. If automation later needs persistent role configuration, implement only the minimal reviewed repository-scoped input and test its failure cases.

Static design review: the integration target is confirmed by the previously authorized merges; repository metadata agrees with that role. The optional mirror matches its upstream source. No protected-branch status checks or repository rulesets were reported by the available repository metadata at the reviewed revision; automated enforcement is not established. These observations are repository-specific evidence, not portable defaults.

Verify original/fork layouts, arbitrary role names, renamed default branch, absent/conflicting/stale assignments, wrong repository and attempted mirror mutation using synthetic Git/repository fixtures before claiming A16 implementation evidence. Check head/base drift and required-check identity under A13. No automated role checks or protection changes are introduced by this record. Acceptance records the role decision only; governance adoption and technical verification remain separate.
