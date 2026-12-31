---
type: Acceptance Criteria
status: accepted
title: Core acceptance criteria
description: Observable gates for each requirement and slice.
tags:
- testing
---

# Acceptance criteria

Explicit approval: 2026-12-31, reviewed revision `19a33bc01bf3273226aab1fe1c11be6edd26e1ba`. Accepted gates, not passing-test claims. Use synthetic fixtures unless a separately approved isolated real check is required. Apply gates per slice; future scope is not a passed check. Requirements and tasks are located through the [core router](index.md).

### A01 — Installed package
**Covers:** R01,R05,R15,P05,P09

Fresh no-checkout uvx, tool and wheel installs expose both entry points; help, import, diagnosis and MCP initialize have no browser download or session mutation. Auth-extra compatibility tested against the reviewed packaging decision. Runtime skill works without development tree; its chosen distribution is verified separately. Test from another cwd and arbitrary source ref.

### A02 — Browser provisioning
**Covers:** R02,R05,P01,P03,P09

Missing-browser fixture invokes official installer in current interpreter only after consent. Real isolated browser install/launch smoke without Buhl; repeat yields zero downloads. Cancellation, noninteractive denial, corrupt download, network, rights and incompatible browser fail with no session change.

### A03 — Offline diagnosis
**Covers:** R03,P02,P04,P11

Missing and populated synthetic homes remain unchanged; zero subprocess/network calls. Missing package/binary, unsafe path, session presence and unchecked live state distinguished. Valid structured output contains no private path or secret sentinel.

### A04 — Login and child process
**Covers:** R04,R07,P02,P03,P04

Fake browser covers success only after persistence, missing binary, cancellation, timeout, launch/profile/state failure. No raw sensitive trace or premature success; child failure observable. No download without explicit consent. Real SSO/2FA only in separately approved bounded verification after applicable offline safety and denial evidence under R06/R07/R08/R10; normal login requires the applicable verified live evidence.

### A05 — Reproducible distribution
**Covers:** R05,R13,P09,P15,P18

Clean locked build, inventory direct/transitive/build/browser versions, compare actual uvx resolution and approved constraints; mismatches fail. Inspect wheel/license metadata and preserve upstream notices. No claim that lock alone pins uvx.

### A06 — API and identity boundary
**Covers:** R06,R14,P02,P03,P10,P11

Parameterized routing for fallback years and special types; runtime config, unknown cluster/version, timeout/malformed JSON, foreign redirect and host tests. Zero credential transfer to foreign origin, no unapproved live calls. Wrong or ambiguous year/type/case refuses affected operation. Verify offline contract/risk, allowed host/operation, state and recovery prerequisites before separately approved bounded live verification; reject unknown effects, out-of-scope data and missing scope/approval or stop conditions. Record actual verification evidence before normal live use.

### A07 — State protection and recovery
**Covers:** R07,R10,P01,P02,P04,P11,P12

Temp homes test XDG/override, aliases, symlinks, permissions, corrupt state, conflicting writers, interrupted atomic write and stale locks. No unauthorized original overwrite. Sentinel secrets absent from logs/args/output/intermediates; recovery detects wrong keys/tampering. Migration requires consent and verified recovery; aborted migration preserves originals.

### A08 — Local interface contract
**Covers:** R08,R12,P02,P03,P06

Installed stdio client initializes, lists and calls safe tool; stdout protocol only, no unexpected browser/network. Before the initial installed slice leaves isolated tests, verify shared default-deny through installed CLI and minimal installed MCP denial tests: all WISO-dependent calls including anonymous calls, legacy credential reads and persistent tax/session mutations are denied before side effects. Verify only explicitly permitted harmless local operations and separately authorized browser setup. Extend installed protocol coverage in the subsequent slice. Before normal read-only use, verify the exact permitted profile after cumulative applicable offline and separately approved live verification under R06/R07/R08/R10. Test direct writes, generic actions, save/delete, credential export, unverified reads and indirect submission. Caller flags, test paths and legacy interfaces cannot bypass policy; denied operations cause zero unauthorized side effects. Separately authorized local admin and recovery-backed maintenance are scoped; actual tax-data writes remain disabled until the A10 write-enablement gate is verified. Retain interface compatibility or document reviewed differences.

### A09 — File and content safety
**Covers:** R09,R10,P01,P02,P03,P04,P12

Traversal, symlink, unknown ref, format/size, existing export and prompt injection fixtures fail without unauthorized filesystem/network action. Approved synthetic export creates new owner-only file; no unsolicited transfer or retained chat.

### A10 — Approval and recovery
**Covers:** R06,R07,R10,P01,P02,P12,P13

**Denial gate (before applicable scoped live verification):** Classify effects; unknown or unsupported effects refuse. Missing recovery, consent, stale/replayed approval, wrong case/year, concurrency and unknown generic action yield zero unauthorized writes through CLI and MCP. A case plan never authorizes a separate account/privacy/legal agreement; unknown or failed agreement status blocks creation, and no automatic acceptance occurs. Dynamic transport allowlist tests deny direct/indirect submission without live submission tests. Before scoped live verification, establish applicable offline denial and recovery evidence; independently approve only the bounded verification allowed by R06, not a bypass of the pre-production policy. Before write enablement, denial tests establish that no unapproved write path exists, not that an approval execution mechanism already works.

**Write-enablement gate (controlled mutation scope only):** Verify the independent approval and recovery workflow in an isolated target; PDF alone fails. Fault at each batch boundary preserves reconciliation evidence and blocks uncertain continuation. Repeat denial tests with controlled writes enabled.

### A11 — Optional remote boundary
**Covers:** R08,R11,P03,P04,P09

Default no listener. Approved isolated remote profile tests missing/wrong tokens, audience, scopes, replay, session mismatch, redirects, parallel clients; non-root limited mounts and no host secrets. Local admin separate; read-only gate holds. No unapproved Internet test.

### A12 — Regression and isolation
**Covers:** R12,P06,P07,P18

Existing tests or justified equivalents execute in locked isolated environment; block unexpected networking and real home access. Relevant red/green regression evidence and coverage with exact revision/tool; no invented results. Test specific safety invariants and installed artifact/protocol.

### A13 — Change-aware CI and licensing
**Covers:** R05,R12,R13,R16,P14,P15,P16,P17,P18

Test selector on prose-only, Python, dependencies, executable docs/contracts, skill, policy, deleted/renamed files, mixed and unknown changes, incomplete diff and selector edits. Prose-only does not start Python matrix; required jobs execute and final gate rejects missing/failed/cancelled/unknown evidence. Renamed integration role still works. Review gate changes independently. Verify the reviewed pinned Python/toolchain versions, documented dependency justification and applicable style/type checks; least permissions, redacted security checks; simulate block findings and stale/failed advisory checks. License inventory and `reuse lint` pass only after reviewed attribution; missing required annotation fails. No automated upstream mutation or release. Release checks include actual SBOM/integrity/license evidence.

### A14 — Support matrix
**Covers:** R06,R14,P02,P11

Real install/protocol/browser checks for each claimed OS/arch/Python tuple and revision; live SSO/API support separately proved. Parameterized synthetic EST years 2019–2026 do not prove live support. Anonymous probes are live operations: require separate bounded R06 approval and applicable offline host/operation, state, denial and effect/recovery checks first. Unknown effects remain blocked; no pre-production bypass. Unverified combinations labelled as such; normal live support requires actual scoped verification evidence.

### A15 — Native docs and routing
**Covers:** R15,P05,P06,P08,P19

Validate metadata, IDs, links, sources and index/README pairs against the document-reference convention. Deterministic checks resolve each task/ADR artifact reference uniquely to its existing record via a direct link or domain router; verify identity, target existence and explicit lifecycle metadata where applicable, including consistency of displayed status with the canonical record. Test valid backlog dependencies, valid existing draft/accepted references, unknown or ambiguous IDs, missing/deleted targets and inconsistent explicit status. A planning ID alone is not an artifact reference target; descriptive prerequisites remain valid. Review prose separately for semantic misuse, including drafts treated as approval; no automated interpretation of arbitrary prose, second registry or blanket ban on valid record IDs. Add/move an existing spec/task through local routers without changing generic agent entrypoints. A normal task can discover relevant context without loading all docs; review duplicated or irrelevant mandatory reading. No dependency of runtime skill on engineering files. English engineering/German user guidance reviewed; current dry-run, sample, save, agreement and credential limitations accurately disclosed without engineering dependencies; actual examples tested; generated reference drift checked once implemented. Decisions include alternatives and confirmation; drafts identify pending approval, accepted decisions require actual approval evidence in the canonical record. No fabricated evidence.

### A16 — Portable repository governance
**Covers:** R06,R16,P08,P15,P16,P17

Exercise integration roles on original, fork and arbitrary names; missing, stale or conflicting role evidence and wrong repository stop before ref mutation. Proposed role configuration cannot authorize its own changes. Test stale base/head and attempted mirror mutation; verify the reviewed base/head are bound by the integration path. Optional mirror remains untouched by topic work; separate manual synchronization requires explicit authorization and review; no automatic sync or upstream PR. Scoped topic and own commit history checked; inherited upstream history exempt. Review exact head/base, IDs, decisions, checks and approval; no unauthorized merge, rewrite, release or attribution removal.
