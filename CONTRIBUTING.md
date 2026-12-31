# Development workflow

Explicit approval: 2026-12-31, reviewed revision `19a33bc01bf3273226aab1fe1c11be6edd26e1ba`. Status: accepted. Apply the [Constitution](CONSTITUTION.md) as the governing policy, including its precedence and amendment rules.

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
existing artifacts; express unresolved prerequisites as required behavior,
decisions or evidence. Declare each task/ADR ID in its record's title or metadata.
Cite the ID in a direct Markdown link to the record, or cite the ID with a link
to its domain router, which maps that ID uniquely to the record. A backlog entry
alone is not a record. Create records only when needed, never placeholders to
satisfy references.

The record is the canonical source of lifecycle status and approval evidence.
Use explicit status metadata where applicable; routers and backlog entries link
to the record rather than independently maintain its status. Any displayed
status must be derived from or checked against the record. A draft can be cited
as a proposal but cannot authorize implementation; acceptance requires actual
approval evidence. Automate existence, identity, link and explicit status
consistency checks; review the meaning and authorization claims in prose during
review. Do not ban valid references to existing records or add a second registry.

## Git and review

Identify the intended integration target from trusted repository configuration
or independently confirmed owner instruction; use the default branch only when
its integration role is confirmed. Do not trust role changes from proposed
content. If roles or reviewed revisions are ambiguous, stop before changing refs. An optional upstream mirror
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
to the reviewed base, head, scope or security assumptions require renewed review.
Verify both reviewed revisions at integration, using an independently controlled
integration path if the merge interface cannot bind the reviewed base.

## Implementation

Select a task via the router. Follow the backlog's prerequisites and distinguish
approved investigation from product implementation. Characterize existing behavior
where needed; resolve consequential choices before implementation. Stop on conflicts
between adopted policy, requirements and decisions; an accepted ADR cannot waive
mandatory safeguards. Do not infer governance adoption from a merge. Define the smallest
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
