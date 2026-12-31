---
type: Architecture Decision
status: draft
title: D08 — Engineering toolchain
description: Minimal reproducible development, verification and supply-chain controls.
tags:
- architecture
- engineering
- security
sources:
- id: uv
  resource: https://docs.astral.sh/uv/concepts/projects/sync/
  title: uv locking and synchronization
- id: uvcli
  resource: https://docs.astral.sh/uv/reference/cli/
  title: uv command reference
- id: groups
  resource: https://docs.astral.sh/uv/concepts/projects/dependencies/
  title: uv dependency groups
- id: pytest
  resource: https://docs.pytest.org/en/stable/explanation/goodpractices.html
  title: pytest integration practices
- id: socket
  resource: https://github.com/miketheman/pytest-socket
  title: Python socket test guard
- id: coverage
  resource: https://coverage.readthedocs.io/en/latest/branch.html
  title: Coverage.py branch measurement
- id: ruff
  resource: https://docs.astral.sh/ruff/rules/
  title: Ruff rule inventory
- id: mypy
  resource: https://mypy.readthedocs.io/en/stable/existing_code.html
  title: Gradual type checking
- id: audit
  resource: https://github.com/pypa/pip-audit
  title: Python vulnerability audit and limitations
- id: leaks
  resource: https://github.com/gitleaks/gitleaks
  title: Local secret scanning
- id: actions
  resource: https://docs.github.com/en/actions/reference/security/secure-use
  title: GitHub Actions secure use
- id: actionlint
  resource: https://github.com/rhysd/actionlint
  title: Workflow static checks
- id: zizmor
  resource: https://docs.zizmor.sh/usage/
  title: Workflow security audit modes
- id: schedule
  resource: https://docs.github.com/en/actions/how-tos/manage-workflow-runs/disable-and-enable-workflows
  title: Scheduled workflow activation and inactivity
- id: yaml
  resource: https://yaml.dev/doc/ruamel.yaml/api/
  title: YAML safe loading and duplicate keys
- id: markdown
  resource: https://markdown-it-py.readthedocs.io/en/latest/using.html
  title: Markdown token parsing
- id: reuse
  resource: https://reuse.software/spec-3.3/
  title: REUSE Specification 3.3
- id: reusetool
  resource: https://github.com/fsfe/reuse-tool/blob/main/pyproject.toml
  title: REUSE tool licensing metadata
---

# D08 — Engineering toolchain

Approval pending. R05, R12–R16; A05, A12–A16. The [core specification](../../specs/001-core/spec.md) and [acceptance criteria](../../specs/001-core/acceptance.md) define the required outcomes. This record selects a minimal toolchain design, not actual resolved versions, compliance or implementation evidence.

## Context and decision drivers

The historical package has Hatchling, pytest and 32 test functions, no committed development lock or CI. The current manifest still has the optional auth and dev extras. Preserve the accepted [installation decision (D01)](d01-installation-and-dependencies.md) and [local interface contract (D02)](d02-local-interface-contracts.md). The first packaging investigation must distinguish historical and candidate manifests. Keep tools separate from the runtime distribution and avoid requiring new services, credentials or automatic repository mutation.

## Options considered

- Build on uv, existing pytest/Hatchling, a small Python check entry point and focused local scanners.
- Add a second environment/task manager (tox, nox, Poetry or Make as required infrastructure), multiple linters or an all-in-one hosted security suite.
- Rely on manual review and optional GitHub-native scanners only.

Choose the first option. The second duplicates orchestration or requires an additional platform; the third cannot provide portable, reproducible mandatory checks. Native GitHub protections can complement, not replace, portable checks. Add another tool only for a demonstrated coverage gap.

## Proposed decision

### Development and code quality

| Capability | Selected candidate | Boundary |
| --- | --- | --- |
| Resolution/build | uv, Hatchling, Git | Keep the accepted packaging contract; one development lock and reviewed consumer/build constraints. |
| Tests | pytest | Retain the existing suite or justified equivalents; fixtures, parametrization, HTTPX MockTransport and installed entry points. |
| Isolation guard | pytest-socket | Deny Python socket use by default; not a process or OS sandbox.[^socket] |
| Coverage | Coverage.py directly | Branch and statement measurement; no extra pytest-cov dependency or speculative percentage.[^coverage] |
| Formatting/lint/static security | Ruff | Non-mutating format and correctness/import/style checks; explicitly select relevant S rules for Python SAST.[^ruff] |
| Type checking | mypy | Gradual checks on existing code and strict new safety/interface boundaries; no blanket ignore of missing types.[^mypy] |

Keep `[project.optional-dependencies].dev` compatible for existing consumers while moving the canonical engineering environment to PEP 735 dependency groups. Reuse the same pytest requirement where possible; avoid a second divergent dev graph. Separate application test/quality, docs and security-tool groups so prose checks do not install the application or its browser stack. uv resolves groups together; any incompatibility requires an explicitly reviewed isolated locked tool environment, not silent removal of a gate.[^groups] Exact tool and Python versions, transitive graphs, binary digests and action commit SHAs must be reviewed before adoption in the executable foundation. No versions guessed from documentation. Require compatible tool versions on the claimed platform/Python combinations; tools may run on a separately reviewed engineering interpreter where necessary.

Use `uv lock --check` and locked sync/run, never implicit lock updates in mandatory checks.[^uv][^uvcli] Provision reviewed dependencies in a separate phase; execute offline checks against the provisioned environment without sync or download. Build wheel/sdist with reviewed build constraints and inspect installed metadata, licenses, entry points and actual dependency graph. A lock export alone does not prove consumer or build resolution. Candidate macOS ARM64/Python 3.14 first, then the required macOS/Linux combinations; record actual runner architecture and interpreter, not merely a runner label. Do not claim Windows support.

Measure the historical suite in an isolated synthetic home with no production credentials or WISO access, then test the candidate manifest separately. Record failures and explain any intentional safety-related changed expectations. Use installed-artifact tests outside the checkout; verify imports originate from the intended distribution, not an injected source path.[^pytest] Keep the full small Python suite for affected source, with measured coverage and targeted negative/fault tests. Baseline lint/type findings must be explicitly fixed or narrowly reviewed with scope, rationale and follow-up; no silent global suppression or formatting-only rewrite mixed into safety changes. Ruff S checks are limited static heuristics; retain manual security review and adversarial tests of policy, paths, credentials and side effects rather than assume all Bandit or data-flow rules are covered.

For ordinary tests, set synthetic HOME/XDG/session/browser roots and sanitize environment before imports and collection; never mount or inherit real homes, tokens or profiles. Use pytest-socket as a second guard and verify process-level network/filesystem isolation including subprocesses for application and installed-artifact tests. Only explicitly scoped synthetic loopback/IPC may be enabled. Provisioning and vulnerability queries use separate controlled network phases. Block unexpected egress and real-state access; verify the isolation with negative probes. Python monkeypatches, socket guards and a temporary HOME alone are not security boundaries. If the required runner/platform cannot enforce isolation, do not run the affected tests or label that gate passed. No live WISO tests in ordinary CI.

### Documentation and licensing

Use a small repository-specific validator with ruamel.yaml's safe YAML 1.2 loader (duplicate keys rejected) and markdown-it-py token parsing, HTML disabled and the required table/link syntax explicitly enabled.[^yaml][^markdown] Parse only the repository's supported OKF/Markdown subset; test footnote/source IDs and headings/anchors separately where the parser lacks the extension. Bound file sizes, reject unsafe paths/tags and do not render/execute examples. Validate the applicable metadata, indexes/README pairs, local links/anchors, canonical IDs, source citations and existing-record references per the [document-reference convention](../../CONTRIBUTING.md#document-references). Keep future IDs in the backlog; valid linked existing records and draft status are permitted. Check the actual record for status; human review handles prose meaning and approval claims. No generic NLP, second registry, mandatory docs site, remote link crawling or full OKF conformance claim without corresponding verification. Prose-only edits run these relevant documentation checks; executable examples, schemas, skill instructions and policies also trigger their applicable checks.

Choose REUSE 3.3 and the official `reuse lint` tool. Prefer a central `REUSE.toml` with narrowly reviewed path scopes; preserve existing file notices and root `LICENSE`, add the reviewed SPDX license text under `LICENSES/`, and use appropriate precedence so existing notices are not overwritten.[^reuse] Inventory tracked files, Git history and upstream attribution; resolve ownership and license ambiguities before annotating. No invented blanket copyright. Verify annotations on new/deleted files and actual wheel license metadata; `reuse lint` is a compliance check, not legal clearance or third-party dependency auditing. The REUSE tool itself has mixed licensing including GPL-3.0-or-later; keep it a separately invoked development tool, not bundled or imported by the runtime.[^reusetool] Review the exact tool version and its dependencies as for all other tools.

### DevSecOps and supply chain

| Gate | Selected candidate and scope |
| --- | --- |
| Python SAST | Ruff S rules and targeted safety tests/review as above. |
| Software composition | pip-audit on fully resolved platform-specific inventories, with no dependency re-resolution. Separate runtime, build and engineering dependency sets, including transitive dependencies and marker-specific branches.[^audit] |
| Secrets | Gitleaks CLI, scan relevant tracked content and introduced commit range, initial baseline scan; full redaction and bounded output.[^leaks] |
| Workflow correctness | actionlint on actual workflow/action changes and applicable configuration, pinned binary.[^actionlint] |
| Workflow security | zizmor local offline audit; explicitly identify online-only rules not covered and review action origin/immutable pin, untrusted input and permissions.[^zizmor] |
| License/provenance/capability | REUSE plus reviewed source/artifact digests, license inventory, build and capability review; no automatic execution of unreviewed dependencies. |

Use an approved advisory service for pip-audit (only reviewed package names/versions sent to the service, no code or credentials; private dependency identifiers require separate consent). Audit the actual complete resolved sets, not unconstrained requirements, use pinned input/no-deps or an installed inventory, and reconcile skipped/unknown packages. Never use `--fix` or silently ignore advisories. Failed/unavailable/stale advisory evidence is not a pass. Review current advisory severity and applicability; unknown severity or exposure cannot be automatically treated as low. Block release on relevant high/critical findings, secrets or integrity/safety failures; narrowly justified, time-bounded triage only where the governing policy permits. Include browser/native binaries, build tools, scanner/action versions and other non-Python components in an independent review of vendor advisories, origin, integrity, license and capabilities. pip-audit does not cover these components or detect malicious packages; hashes do not establish trust. Inspect new package/major dependency changes and artifact provenance before executable installation/build (build hooks may run code even during metadata resolution). If source metadata requires execution, review the candidate first and run only in a credential-free isolated resolution/build phase with approved artifact egress; refuse unknown sources. No secrets. Do not add a generic malware scanner without evidence of a coverage gap, and do not claim malware-free software.

At release readiness, export the reviewed Python inventory in CycloneDX format with uv if supported by the selected version, reconcile it with the actual built/installed artifact and supplement separate build/dev, browser and native-component inventory. Record source revision, build environment, artifact SHA-256, license notices and provenance; incomplete inventory or unverifiable artifacts block release. No automatic publication, signing service or generated release workflow in this decision.

### Shared local/CI interface

Implement one small versioned Python check entry point using stdlib orchestration and the pinned tools, no second task manager. Local use and CI share the same impact classifier, commands and exit/result contract. Separate explicit setup/fix from non-mutating checks; scratch outputs are isolated from the tracked tree. Report exact revision/tool/platform, selected scopes, results and redacted evidence. Only `passed` or demonstrably `not_applicable` for all required checks permits the final gate to pass; failed, skipped without justification, cancelled, missing or unknown evidence blocks. Do not mark an unimplemented mandatory check as passed.

Use GitHub Actions as a thin adapter with a stable always-run aggregate quality job. Run on pull requests regardless of path/branch name, integration pushes with a verified integration role, explicit manual invocation and separate scheduled security/update discovery. No workflow-level path filters that suppress the required gate. Classify complete Git diffs for exact reviewed base/head with adequate history, including both rename sides, additions/deletions and union of mixed changes. Missing/ambiguous/incomplete diff runs all conservatively applicable checks or blocks. Policy/check/selector/config changes require independent review against trusted base and conservative coverage. Test the classifier and aggregate gate including absent jobs, changed required check logic, cancelled/failed/stale results and renamed integration branch. A self-modified workflow cannot be its own approval evidence.

| Impact | Minimum selected scope (union for mixed changes) |
| --- | --- |
| Plain docs | Docs/reference, license and secret checks; no application install or Python test matrix. |
| Runtime source/tests/package/lock | Full small regression suite, style/types/SAST, applicable install/contract and composition checks; relevant docs/license/secrets. |
| Executable docs, schemas, skill or policy | Relevant contract/safety tests plus docs/license/secrets; full suite if impact is uncertain. |
| Workflow/check/tool configuration | Workflow syntax/security, check/classifier tests, conservatively applicable downstream checks, license/secret and tool dependency review. |
| Unknown/incomplete | Conservative applicable union or fail closed. |

Keep workflows independent of owner/remote/branch names. No self-hosted runner with personal state, secrets on untrusted PRs, privileged pull_request_target execution of proposed code, writable token, unreviewed external upload or cross-trust cache reuse. Use least privileges, ephemeral clean runners, checkout without persisting credentials, verified full action SHAs and pinned tool binaries; keep the trusted gate and scanner configuration independent of unreviewed changes (read base policy for comparison; execute proposed code only in an unprivileged isolated test job); untrusted inputs are data, not shell interpolation. Check exact head/base and gate evidence with trusted policy before merging.[^actions] Actual ruleset/required-check availability and role configuration must be reviewed before claiming enforced merges; this document does not modify repository settings.

Schedule daily advisory checks and weekly update discovery independently of code changes, with approved network access and no repo writes. An isolated `uv lock --upgrade --dry-run` is a candidate update-discovery mechanism; compare with the existing graph and include build/consumer/tool/browser/action update sources. Report, never auto-update, open PRs, install into a user environment or merge. GitHub schedules depend on the default branch and may be disabled in forks or inactive public repos.[^schedule] Verify enablement, actual run freshness and completeness before claiming the recurring gate; missing/stale runs require an explicit manual check or approved evidenced alternative. Do not change upstream mirror or automate integration.

## Consequences and confirmation

The design adds development-only tools with separate responsibilities. No new runtime dependency beyond the accepted installation decision, no hosted scanner subscription, no mandatory pre-commit hooks, no broad style rewrite, no duplicated status registry. Pin and review chosen tool versions, transitive licenses and artifact provenance during the bounded packaging investigation before executable adoption; a design approval is not version or licensing clearance. The governance baseline is merged but its draft lifecycle remains unchanged by this record.

Observed local investigation: Linux x86_64, Python 3.13.5, uv 0.10.0, Git 2.47.3, pytest 9.0.2, Coverage.py 7.13.3, ruamel.yaml 0.18.17, markdown-it-py 4.2.0 and Playwright 1.57.0. uv help exposes locked sync/export, isolated groups, CycloneDX export and lock dry-run/upgrade flags (syntax only). A tiny synthetic parser probe rejected duplicate YAML keys and recognized a table link while ignoring code examples; not a repository validator. pytest-socket, Ruff, mypy, pip-audit, reuse, Gitleaks, actionlint, zizmor, Hatchling and MCP were unavailable locally. No new packages installed, no repository test, actual dependency resolution, scanner run, CI or platform acceptance performed. Local versions are observations, not selected pins.

After design approval and confirmation of applicable governance/roles, perform the bounded packaging investigation using the accepted installation and interface decisions. Record actual resolution/build evidence, candidate tool versions/licenses/provenance and isolation capability, then review the executable foundation before product implementation. Preserve the unresolved installation evidence if blocked; do not generate a fabricated lock. Complete the applicable A05/A12/A13/A15/A16 subsets with real checks before proceeding; release evidence remains separate.

[^uv]: [uv locking and synchronization](https://docs.astral.sh/uv/concepts/projects/sync/).
[^uvcli]: [uv command reference](https://docs.astral.sh/uv/reference/cli/).
[^groups]: [uv dependency groups](https://docs.astral.sh/uv/concepts/projects/dependencies/).
[^pytest]: [pytest integration practices](https://docs.pytest.org/en/stable/explanation/goodpractices.html).
[^socket]: [Python socket test guard](https://github.com/miketheman/pytest-socket).
[^coverage]: [Coverage.py branch measurement](https://coverage.readthedocs.io/en/latest/branch.html).
[^ruff]: [Ruff rule inventory](https://docs.astral.sh/ruff/rules/).
[^mypy]: [Gradual type checking](https://mypy.readthedocs.io/en/stable/existing_code.html).
[^audit]: [Python vulnerability audit and limitations](https://github.com/pypa/pip-audit).
[^leaks]: [Local secret scanning](https://github.com/gitleaks/gitleaks).
[^actions]: [GitHub Actions secure use](https://docs.github.com/en/actions/reference/security/secure-use).
[^actionlint]: [Workflow static checks](https://github.com/rhysd/actionlint).
[^zizmor]: [Workflow security audit modes](https://docs.zizmor.sh/usage/).
[^schedule]: [Scheduled workflow activation and inactivity](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/disable-and-enable-workflows).
[^yaml]: [YAML safe loading and duplicate keys](https://yaml.dev/doc/ruamel.yaml/api/).
[^markdown]: [Markdown token parsing](https://markdown-it-py.readthedocs.io/en/latest/using.html).
[^reuse]: [REUSE Specification 3.3](https://reuse.software/spec-3.3/).
[^reusetool]: [REUSE tool licensing metadata](https://github.com/fsfe/reuse-tool/blob/main/pyproject.toml).
