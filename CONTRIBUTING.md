# Development workflow

Status: proposed. The [Constitution](CONSTITUTION.md) governs development.

## Context and language

Use the [specification router](specs/index.md) for requirements, acceptance and
work selection, and the [documentation router](docs/index.md) for decisions.
Read the smallest relevant sections; do not copy normative rules into routers.
Engineering prose, code, tests, commits and PR titles use English. Existing
user guidance and the runtime skill retain German, including domain labels.
Do not translate existing interfaces or duplicate whole documents for style.

## Document references

Keep future work and decision candidates in the backlog. Its planning IDs identify
entries, not existing task specifications or ADRs. Outside the backlog, cite only
existing artifacts; express unresolved prerequisites in terms of required behavior,
decisions or evidence. Link existing task/ADR records through their domain routers
or relevant direct references, respecting their actual lifecycle status. Create
records when needed, never placeholders to satisfy references. Review and validate
both target existence and reference meaning, not just matching IDs.

## Git and review

Identify the intended integration target from explicit repository configuration
or owner instruction; use the default branch only when its integration role is
confirmed. If ambiguous, stop before changing refs. An optional upstream mirror
is not an integration target. Keep its commits and content untouched by topic
work. No hardcoded repository owner, remote, mirror or integration name in
portable scripts or rules. No automatic upstream sync, integration PR or merge.

Use scoped `feature/`, `bugfix/`, `hotfix/`, `release/`, `chore/` branches with
lowercase alphanumeric segments separated by single hyphens or dots (ticket
IDs when available). Validate topic names, not repository-defined trunk roles.
Use Conventional Commits 1.0.0: English imperative `type(scope): description`,
optional body and footers; document nontrivial rationale and actual checks.
Keep logically atomic changes; separate unrelated formatting and dependency
updates. Check introduced own commits, not historical upstream commits.
Genuine imported upstream history must not be rewritten for style compliance.
Review exact head and base, applicable R/A/T IDs, accepted ADRs, full diff,
findings and evidence. Explicit owner approval is required to merge; changes
to the reviewed scope or security assumptions require renewed review.

## Implementation

Select a task via the router. Characterize existing behavior where needed;
resolve consequential choices before implementation. Define the smallest
observable contract and acceptance test; red, green, refactor for code.
Deliver thin vertical slices; keep public interfaces compatible unless a
reviewed security or migration decision requires change. No fabricated red/green
for docs-only changes. Test in isolated homes without production credentials.

## Quality and evidence

Use one versioned local/CI check interface once implemented. Classify changes
by impact; run only necessary tests, with conservative fallback for ambiguous
changes. Always distinguish skipped/not applicable from passing. Regular
advisory checks are independent of functional tests. Required checks are
non-mutating; explicit fixes are separate. Security gate changes require
independent review against trusted policy. Pin tools/actions; minimize job
permissions and keep untrusted code away from privileged credentials.

Record exact commands, revisions, tool/platform versions, actual outcomes and
limitations in PR/check evidence. Keep durable knowledge in its canonical
spec, ADR or test, not a second review log. Do not present proposed commands as
implemented. Update generated references and curated changelog when applicable.
No release without reviewed compatibility, license, security and provenance
evidence plus explicit approval.
