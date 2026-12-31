---
type: Architecture Decision
status: accepted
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

Explicit design approval: 2026-12-31, reviewed revision `18e99fed56832129ba7c2f9ea2867d47c3e355dc`. R01, R02, R05, R12, R14, R15; A01, A02, A05, A12, A14, A15.

## Context and decision drivers

The [core specification](../../specs/001-core/spec.md) records the historical package metadata and observed installation failure. Preserve Hatchling, the two console scripts, Python 3.12+ as the declared floor pending compatibility evidence, and the existing SDK. The reported failure has two independent causes: optional Playwright and a missing matching browser binary. Browser provisioning is an explicit administrative action, not an import or installation hook.

uv tool environments are separate from project environments; transient tool environments can be discarded. A repository lock or Git commit alone does not constrain a consumer's complete dependency graph.[^uv][^uvcli] Playwright selects browser builds for its own version and honors its browser-cache configuration.[^playwright]

## Considered options

- Direct Playwright runtime dependency and a separate explicit browser setup.
- Retain the auth extra and require every launcher to request it, or add a wrapper that always provisions the standard login dependencies.
- Bundle browser binaries or build a platform-specific distribution.

The second option either violates the standard-install contract or duplicates provisioning and complicates both entry points. The third adds large platform-specific artifacts, update and license burdens without demonstrated need.

For reproducibility, consider exact transitive pins in package metadata versus compatible runtime requirements plus separately reviewed consumer constraints and development lock. Metadata pins for every dependency unnecessarily restrict consumers; a lock alone is insufficient.

## Decision

Choose the direct dependency and separate provisioning; use reviewed constraints for reproducible consumer installation.

- Retain distribution name `wiso-steuer-mcp`, scripts `wiso-steuer` and `wiso-steuer-mcp`, source layout and Hatchling. Move Playwright into runtime dependencies; retain `auth = []` as a compatibility extra. No automatic browser download, self-update, additional launcher or PyPI publication.
- Retain official MCP SDK 2.x and the existing `MCPServer` import. Use `mcp>=2.0.0,<3` as the candidate major API boundary, consistent with the SDK's packaging guidance.[^sdk] Validate the actual compatible floor and resolved versions in the candidate spike before promoting its manifest; do not infer Playwright support from the historical minimum. Keep other bounds until compatibility evidence warrants change.
- After approval of this decision, the local interface contract and the engineering toolchain, a bounded packaging spike evaluates the historical manifest separately from the proposed dependency shape (standard Playwright, empty auth extra, candidate MCP major boundary). Record the manifest diff, Python/platform, uv version, resolved runtime/build graph, actual build inputs and blockers; build and inspect the candidate wheel in an isolated synthetic home with no production credentials or WISO access. Permit only reviewed package/artifact sources for resolution; do not distribute or exercise the historical live paths. Resolve the open dependency-resolution gate with that evidence before product implementation. Only the reviewed target shape can underpin its development lock and consumer constraints; a successful baseline build is not proof of the target. Audit licenses, transitive packages, browser revisions and provenance. Do not ship an invented lock or accept a resolver mismatch as success.
- A source ref selects source; the approved runtime and separate build constraints and Python version bound dependency resolution. Platform, index/artifact provenance and build inputs still matter. Convenience installs without constraints remain possible but are not reproducible or verified combinations. For acceptance use a reviewed uv executable, clean working directory and environment, fresh private tool/cache roots, `--no-config` and explicit approved source/index settings; inspect effective UV_* configuration, proxy/CA, interpreter, Git configuration and build settings. Do not inherit unreviewed sources, credentials, overrides or existing tool environments; preserve normal TLS verification. Record the resolved artifact versions, origins and integrity digests separately from version constraints. No hardcoded repository, branch or package index assumptions. Verify installed metadata, both script entry points, dependency graph and browser revision.
- The runtime skill remains a separately consumable directory with its existing relative references. Do not add a wheel-data scheme or MCP skill distribution endpoint in this slice. No engineering documentation dependency.

Illustrative target commands, not current usage instructions. Convenience installation is `uvx --from "$PACKAGE_REF" wiso-steuer doctor`; do not label it reproducible. For acceptance, first establish the reviewed environment above. Retrieve the runtime/build constraint artifacts and their recorded digests from the reviewed immutable source revision (or its verified artifact bundle), without a checkout; compare the digests against independently trusted review evidence before using them. Determine the actual artifact paths and record the reviewed manifest during the packaging investigation; do not fetch constraints from a mutable branch or trust a digest solely because it accompanies a file. Set absolute paths for both constraint files and the reviewed interpreter. Use a fresh private UV_TOOL_DIR and UV_CACHE_DIR for persistent tool-install acceptance, and a fresh isolated browser cache per platform run. The same browser cache may be retained for that run's repeat-setup check.

```sh
uvx --isolated --no-config --python "$PYTHON" --constraints "$CONSTRAINTS" --build-constraints "$BUILD_CONSTRAINTS" --from "$PACKAGE_REF" wiso-steuer doctor
uvx --isolated --no-config --python "$PYTHON" --constraints "$CONSTRAINTS" --build-constraints "$BUILD_CONSTRAINTS" --from "$PACKAGE_REF" wiso-steuer setup
uvx --isolated --no-config --python "$PYTHON" --constraints "$CONSTRAINTS" --build-constraints "$BUILD_CONSTRAINTS" --from "$PACKAGE_REF" wiso-steuer-mcp
uv tool install --no-config --python "$PYTHON" --constraints "$CONSTRAINTS" --build-constraints "$BUILD_CONSTRAINTS" "$PACKAGE_REF"
```

The flags above are present in local uv 0.10.0 help for tool run/install (syntax check only); confirm their behavior with the selected uv version and actual resolved graph. `--no-config` does not sanitize inherited environment variables or prove artifact integrity. Isolated tool runs are not a substitute for a fresh cache when testing resolution.

`PACKAGE_REF` is an explicit reviewed Git reference or wheel, not an implicit registry lookup. A wheel installation is exercised separately in a fresh environment. Setup uses the same interpreter and browser-cache configuration as login; a later independently resolved invocation may need another setup. See [D02](d02-local-interface-contracts.md) for the provisioning and error contract.

## Consequences

Standard CLI/MCP installations include Playwright even for read-only users; only explicit setup downloads a browser. A compatible new Playwright version may require another browser revision. Keep both versions when an existing cache is shared. A reproducibility claim requires the actual resolved graph, build inputs, platform and browser revision, not just commands.

## Confirmation

Static baseline inspection and upstream documentation inform the decision. Observed probe: Linux x86_64, Python 3.13.5, uv 0.10.0, installed Playwright 1.57.0. The official installer dry-run with an isolated cache reported Chromium 1200 (143.0.7499.4), matching the installed package manifest; no binary was downloaded or launched. The offline uvx attempt against the historical source ref exited 1 before dependency resolution because the Git revision was not cached. MCP and Hatchling were not installed in the probe environment. No project wheel, resolved graph, macOS ARM64/Python 3.14 run or protocol result is established.

After engineering toolchain approval, close the resolution gate using actual candidate spike evidence, then complete the engineering foundation checks, including a clean locked build and inspected wheel. Actual uvx/tool/wheel installation and both entry points outside a checkout, with the auth compatibility extra and isolated browser smoke, complete the applicable A01/A02/A05 gates in the installed CLI and protocol slices. Use macOS ARM64/Python 3.14 as the first target; additional combinations require their own A14 evidence. Design acceptance does not establish dependency resolution or platform support. Product implementation remains blocked until the resolution and engineering foundation gates are satisfied.

[^uv]: [uv tool environments](https://docs.astral.sh/uv/concepts/tools/).
[^uvcli]: [uv command reference](https://docs.astral.sh/uv/reference/cli/).
[^sdk]: [MCP SDK v2 tool distribution](https://py.sdk.modelcontextprotocol.io/v2/get-started/real-host/).
[^playwright]: [Playwright browser installation and cache](https://playwright.dev/python/docs/browsers).
