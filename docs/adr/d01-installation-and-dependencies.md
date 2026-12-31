---
type: Architecture Decision
status: draft
title: D01 — Installation and dependencies
description: Checkout-independent tools, browser provisioning and reviewed dependency resolution.
tags:
- architecture
- packaging
sources:
- id: uv
  resource: https://docs.astral.sh/uv/concepts/tools/
  title: uv tool environments
- id: uvcli
  resource: https://docs.astral.sh/uv/reference/cli/
  title: uv command reference
- id: sdk
  resource: https://py.sdk.modelcontextprotocol.io/v2/get-started/real-host/
  title: MCP SDK v2 tool distribution
- id: playwright
  resource: https://playwright.dev/python/docs/browsers
  title: Playwright browser installation and cache
---

# D01 — Installation and dependencies

Status: proposed. T02; R01, R02, R05, R12, R14, R15; A01, A02, A05, A12, A14, A15. Approval pending.

## Context and decision drivers

The [core specification](../../specs/001-core/spec.md) records the historical package metadata and observed installation failure. Preserve Hatchling, the two console scripts, Python 3.12+ as the declared floor pending compatibility evidence, and the existing SDK. The reported failure has two independent causes: optional Playwright and a missing matching browser binary. Browser provisioning is an explicit administrative action, not an import or installation hook.

uv tool environments are separate from project environments; transient tool environments can be discarded. A repository lock or Git commit alone does not constrain a consumer's complete dependency graph.[^uv][^uvcli] Playwright selects browser builds for its own version and honors its browser-cache configuration.[^playwright]

## Considered options

- Direct Playwright runtime dependency and a separate explicit browser setup.
- Retain the auth extra and require every launcher to request it, or add a wrapper that always provisions the standard login dependencies.
- Bundle browser binaries or build a platform-specific distribution.

The second option either violates the standard-install contract or duplicates provisioning and complicates both entry points. The third adds large platform-specific artifacts, update and license burdens without demonstrated need.

For reproducibility, consider exact transitive pins in package metadata versus compatible runtime requirements plus separately reviewed consumer constraints and development lock. Metadata pins for every dependency unnecessarily restrict consumers; a lock alone is insufficient.

## Proposed decision

Choose the direct dependency and separate provisioning; use reviewed constraints for reproducible consumer installation.

- Retain distribution name `wiso-steuer-mcp`, scripts `wiso-steuer` and `wiso-steuer-mcp`, source layout and Hatchling. Move Playwright into runtime dependencies; retain `auth = []` as a compatibility extra. No automatic browser download, self-update, additional launcher or PyPI publication.
- Retain official MCP SDK 2.x and the existing `MCPServer` import. Propose `mcp>=2.0.0,<3` as the major API boundary, consistent with the SDK's packaging guidance.[^sdk] Validate the actual compatible floor and resolved versions before changing the manifest; do not infer Playwright support from the historical minimum. Keep other bounds until compatibility evidence warrants change.
- T03 selects reviewed Python/build/dev/runtime versions and generates the lock and consumer constraints from the same reviewed resolution. Constrain build dependencies separately where relevant. Audit licenses, transitive packages, browser revisions and provenance. Do not ship an invented lock or accept a resolver mismatch as success.
- A source ref selects source; the approved constraints and Python version bound dependency resolution; platform, index/artifact provenance and build inputs still matter. Convenience installs without constraints remain possible but are not reproducible or verified combinations. No hardcoded repository, branch or package index assumptions; no insecure host override. Verify installed metadata, both script entry points, dependency graph and browser revision.
- The runtime skill remains a separately consumable directory with its existing relative references. Do not add a wheel-data scheme or MCP skill distribution endpoint in this slice. No engineering documentation dependency.

Illustrative target commands, not current usage instructions (replace placeholders with an approved source ref, Python interpreter and compatible constraints file):

```sh
uvx --python "$PYTHON" --constraints "$CONSTRAINTS" --from "$PACKAGE_REF" wiso-steuer doctor
uvx --python "$PYTHON" --constraints "$CONSTRAINTS" --from "$PACKAGE_REF" wiso-steuer setup
uvx --python "$PYTHON" --constraints "$CONSTRAINTS" --from "$PACKAGE_REF" wiso-steuer-mcp
uv tool install --python "$PYTHON" --constraints "$CONSTRAINTS" "$PACKAGE_REF"
```

`PACKAGE_REF` is an explicit reviewed Git reference or wheel, not an implicit registry lookup. A wheel installation is exercised separately in a fresh environment. Setup uses the same interpreter and browser-cache configuration as login; a later independently resolved invocation may need another setup. See [D02](d02-local-interface-contracts.md) for the provisioning and error contract.

## Consequences

Standard CLI/MCP installations include Playwright even for read-only users; only explicit setup downloads a browser. A compatible new Playwright version may require another browser revision. Keep both versions when an existing cache is shared. A reproducibility claim requires the actual resolved graph, build inputs, platform and browser revision, not just commands.

## Confirmation

Static baseline inspection and upstream documentation inform the proposal. Observed probe: Linux x86_64, Python 3.13.5, uv 0.10.0, installed Playwright 1.57.0. The official installer dry-run with an isolated cache reported Chromium 1200 (143.0.7499.4), matching the installed package manifest; no binary was downloaded or launched. The offline uvx attempt against the historical source ref exited 1 before dependency resolution because the Git revision was not cached. MCP and Hatchling were not installed in the probe environment. No project wheel, resolved graph, macOS ARM64/Python 3.14 run or protocol result is established.

Before T04, confirm compatible candidate versions with a clean locked build and inspected wheel in T03; actual uvx/tool/wheel installation and both entry points outside a checkout, with the auth compatibility extra and isolated browser smoke, complete the applicable A01/A02/A05 gates in T04/T05. Use macOS ARM64/Python 3.14 as the first target; additional combinations require their own A14 evidence. The failed resolution remains open T02 evidence; no implementation authorization or support claim follows from this draft.

[^uv]: [uv tool environments](https://docs.astral.sh/uv/concepts/tools/).
[^uvcli]: [uv command reference](https://docs.astral.sh/uv/reference/cli/).
[^sdk]: [MCP SDK v2 tool distribution](https://py.sdk.modelcontextprotocol.io/v2/get-started/real-host/).
[^playwright]: [Playwright browser installation and cache](https://playwright.dev/python/docs/browsers).
