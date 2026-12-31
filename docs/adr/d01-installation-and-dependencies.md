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
- id: mcppypi
  resource: https://pypi.org/project/mcp/2.0.0/
  title: MCP SDK 2.0.0 release metadata
- id: mcprelease
  resource: https://pypi.org/project/mcp/2.4.1/
  title: MCP SDK 2.4.1 release and publisher metadata
- id: hatchpypi
  resource: https://pypi.org/project/hatchling/1.33.0/
  title: Hatchling 1.33.0 release metadata
- id: pwpypi
  resource: https://pypi.org/project/playwright/1.66.1/
  title: Playwright 1.66.1 release and publisher metadata
- id: httpxpypi
  resource: https://pypi.org/project/httpx/0.29.0/
  title: HTTPX 0.29.0 release metadata
- id: typerpypi
  resource: https://pypi.org/project/typer/0.27.1/
  title: Typer 0.27.1 release metadata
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

### Bounded packaging investigation — 2026-12-31

The separately authorized investigation used integration revision `65848b4a53f6541b554771811487c187da0ac9ba`. The historical upstream manifest and the integration manifest have identical Git blob `1f256b6b7bef638dd9525de1e7f72f1c68dbf486`; the locally reconstructed historical manifest matched that blob. In temporary directories only, evaluate the accepted runtime/extra change and an engineering variant with the groups from the [engineering toolchain (D08)](d08-engineering-toolchain.md). Keep the original Python floor, Playwright lower bound, other runtime requirements, Hatchling and entry points unchanged pending actual compatibility evidence.

```diff
-    "mcp>=2.0.0",
+    "mcp>=2.0.0,<3",
+    "playwright>=1.44",
-auth = ["playwright>=1.44"]
+auth = []
```

The engineering variant additionally uses the test group (pytest>=8.0, pytest-socket, coverage, ruff, mypy), docs group (ruamel.yaml, markdown-it-py) and security group (pip-audit, reuse); the compatibility dev extra is unchanged. These are experimental requirements, not pins, installations or changes to the tracked manifest. Separate non-Python scanner binaries remain to be reviewed.

| Manifest input | SHA-256 |
| --- | --- |
| Historical | `2e52110d6d0c956e934c0b17d7d11d72521a9c3931ce60c0a2f2215d072d1d82` |
| Candidate runtime/extra | `f3b08c0b4bf753bd660fe8aa7e6086094bd657f6e859ace3833060d59bf8eeb7` |
| Candidate plus engineering groups | `c5bffbd1e57839c2645143514ac41795dc1c973e03ac1a712e7da1e162fe16e9` |

Actual environment: Linux x86_64, CPython 3.13.5, uv 0.10.0, Git 2.47.3. Installed metadata only: HTTPX 0.28.1, Typer 0.26.3, Playwright 1.57.0, pytest 9.0.2, coverage 7.13.3, ruamel.yaml 0.18.17, markdown-it-py 4.2.0; MCP, Hatchling, pytest-socket, Ruff, mypy, pip-audit and reuse absent. These are pre-existing environment observations, not the resolved project graph. Python 3.14 and macOS ARM64 execution were unavailable.

Clean environment (`env -i`), synthetic home/config/state/temp directories, private initially empty uv caches, no configuration or automatic Python downloads. The direct HTTPS probes to the public PyPI MCP/Hatchling metadata and simple index failed with DNS error -3 (temporary failure in name resolution). Fetching a published Hatchling wheel through the artifact download facility also failed. No alternative unreviewed index, inherited cache or proxy was used. Offline resolution ran with `unshare -Urn`; the isolated namespace had only loopback, and parent and child TCP probes failed with network unreachable. Filesystem isolation of arbitrary build/test code was not established; no such code was executed. No project imports, WISO calls, new package installs, browser execution or download.

#### Reproduction evidence — 2026-12-31

Retained original manifests and ten diagnostic logs were checked against a new execution. All three SHA-256 values above and the historical Git blob matched; all ten rerun logs were byte-identical to their retained originals. The following records the verified rerun conditions, not an assertion that every historical invocation was identical. Historical HTTPS/download failures above are earlier observations, not repeated artifact downloads.

Reconstruct the staged manifest bytes from the historical blob and the runtime/extra diff above. For the engineering variant, insert the following lines (including the trailing blank line) immediately before `[project.scripts]` in the candidate manifest. Preserve LF and the final newline; check the three digests before running.

```toml
[dependency-groups]
test = ["pytest>=8.0", "pytest-socket", "coverage", "ruff", "mypy"]
docs = ["ruamel.yaml", "markdown-it-py"]
security = ["pip-audit", "reuse"]

```

Use a new private root (`umask 077; ROOT=$(mktemp -d)`) with directories home, config, state, data, tmp, cache, tool, python, logs, work/baseline, work/candidate and work/engineering. Stage only the respective verified manifest as `pyproject.toml` in each work directory and the required input files below, each requirement on its own LF-terminated line. No source imports or build hooks. Exact input contents in order:

| Work directory / input | Requirements (semicolon separates lines) |
| --- | --- |
| baseline/runtime.in | httpx>=0.27; typer>=0.12; mcp>=2.0.0 |
| candidate/runtime.in | httpx>=0.27; typer>=0.12; mcp>=2.0.0,<3; playwright>=1.44 |
| candidate/build.in | hatchling |
| engineering/test.in | pytest>=8.0; pytest-socket; coverage; ruff; mypy |
| engineering/docs.in | ruamel.yaml; markdown-it-py |
| engineering/security.in | pip-audit; reuse |

Actual rerun wrapper (Bash; `ROOT` is the fresh staging root above; commands are investigation-only, not an installed-project workflow):

```sh
run() {
  local name=$1 dir=$2; shift 2
  mkdir "$ROOT/cache/$name" || return 2
  local rc=0
  (cd "$ROOT/work/$dir" &&
    env -i PATH=/opt/pyvenv/bin:/usr/bin:/bin HOME="$ROOT/home" \
      XDG_CONFIG_HOME="$ROOT/config" XDG_STATE_HOME="$ROOT/state" \
      XDG_DATA_HOME="$ROOT/data" XDG_CACHE_HOME="$ROOT/cache/$name" \
      TMPDIR="$ROOT/tmp" UV_CACHE_DIR="$ROOT/cache/$name" \
      UV_TOOL_DIR="$ROOT/tool" UV_PYTHON_INSTALL_DIR="$ROOT/python" \
      LC_ALL=C.UTF-8 unshare -Urn /opt/pyvenv/bin/uv \
      --no-config --offline --no-python-downloads "$@" \
      --default-index https://pypi.org/simple
  ) > "$ROOT/logs/$name.log" 2>&1 || rc=$?
  printf '%s exit=%s\n' "$name" "$rc"
  test "$rc" = 1
}
compile() {
  local name=$1 dir=$2 input=$3
  run "$name" "$dir" pip compile --no-build \
    --python /opt/pyvenv/bin/python "$input" \
    -o "$ROOT/work/$dir/$name.out"
}
compile baseline-runtime baseline runtime.in
compile candidate-runtime candidate runtime.in
compile candidate-build candidate build.in
compile engineering-test engineering test.in
compile engineering-docs engineering docs.in
compile engineering-security engineering security.in
run target candidate pip compile --no-build --python-version 3.14 \
  --python-platform aarch64-apple-darwin runtime.in \
  -o "$ROOT/work/candidate/target.out"
for dir in baseline candidate engineering; do
  run "$dir-lock" "$dir" lock --dry-run --no-build \
    --python /opt/pyvenv/bin/python
done
```

The wrapper is a formatting-equivalent transcription of the executed resolver arguments and environment. Each invocation uses a fresh cache. Exit 1 alone is not sufficient: inspect each diagnostic and absence of generated outputs.

| Rerun / log name | Exit | Missing cache dependency |
| --- | --- | --- |
| baseline-runtime | 1 | httpx |
| candidate-runtime | 1 | httpx |
| candidate-build | 1 | hatchling |
| engineering-test | 1 | pytest |
| engineering-docs | 1 | ruamel-yaml |
| engineering-security | 1 | pip-audit |
| target (metadata for macOS ARM64 / Python 3.14) | 1 | httpx |
| baseline-lock | 1 | httpx |
| candidate-lock | 1 | httpx |
| engineering-lock | 1 | httpx |

All ten logs contained the phrases `was not found in the cache` and `Packages were unavailable because the network was disabled.` The representative runtime diagnostic identified `httpx>=0.27` and concluded unsatisfiability under the offline cache conditions, not a conflict between package constraints. The target log also contained `The requested Python version 3.14 is not available; 3.13.5 will be used to build dependencies instead.` No output requirements file, lock or wheel was found in the fresh staging tree.

Network probes rerun separately with `env -i PATH=/opt/pyvenv/bin:/usr/bin:/bin HOME="$ROOT/home" LC_ALL=C.UTF-8`:

- Outside the new network namespace, Python `socket.getaddrinfo("pypi.org", 443)` returned `EAI_AGAIN (-3): Temporary failure in name resolution`.
- Inside `unshare -Urn /opt/pyvenv/bin/python`, `socket.if_nameindex()` returned only `[(1, 'lo')]`. A TCP socket with a two-second timeout and `connect_ex(("1.1.1.1", 443))` returned `ENETUNREACH (101)` both directly and in a child Python process invoked via `subprocess.run([sys.executable, "-c", code], check=True)` with the same socket probe. No successful connection.
- This establishes the observed DNS failure and negative network tests, not complete filesystem isolation, exhaustive egress testing, or an online resolver execution. Intentionally offline empty-cache runs cannot establish online resolution or dependency incompatibility.

The original and rerun attempts all reported cache misses with network disabled. The target metadata-only attempt is not target execution evidence. The three project lock attempts used manifest-only staging, not a complete checkout. No resolution output, uv.lock or wheel was produced. These failures establish missing accessible package metadata/artifacts, not incompatible requirements. A real build and wheel inspection were not attempted: the build backend could not be resolved and a complete verified source/build environment was not staged.

Independent public release metadata review (observed 2026-12-31), not artifact verification: MCP 2.0.0 (MIT, Python >=3.10) documents the required MCPServer import; the release listing showed MCP 2.4.1 (MIT, Python >=3.11) with advertised provenance metadata. Neither establishes compatibility of the project's SDK usage.[^mcppypi][^mcprelease] Hatchling 1.33.0 (MIT) and Playwright 1.66.1 (Apache-2.0) advertise release provenance metadata and Python >=3.10; HTTPX 0.29.0 lists the SPDX license expression BSD-3-Clause and no release-file provenance, and the Typer 0.27.1 release identifies MIT licensing and vendored Click, which must be included in the eventual inventory.[^hatchpypi][^pwpypi][^httpxpypi][^typerpypi] These observations are not selected versions, proof of artifact integrity, a complete transitive license inventory or clearance. No downloaded bytes, independently verified publisher identity, artifact integrity check, attestation validation, advisory audit or resolved build/runtime/engineering graph exists.

**Resolution gate remains open.** Continue only in a credential-free isolated environment with reviewed package index/artifact access (or a complete independently reviewed artifact/metadata bundle) and the target interpreter/platform. Verify isolation before executing any build hook or product/test code; resolve and inspect the actual graphs and artifacts, review licenses/provenance and tool versions, then complete the engineering foundation. Do not promote the experimental manifest or manufacture a lock from public listings. The accepted architecture decision is unchanged; no implementation, support, or release authorization follows from this partial investigation.

[^uv]: [uv tool environments](https://docs.astral.sh/uv/concepts/tools/).
[^uvcli]: [uv command reference](https://docs.astral.sh/uv/reference/cli/).
[^sdk]: [MCP SDK v2 tool distribution](https://py.sdk.modelcontextprotocol.io/v2/get-started/real-host/).
[^playwright]: [Playwright browser installation and cache](https://playwright.dev/python/docs/browsers).
[^mcppypi]: [MCP SDK 2.0.0 release metadata](https://pypi.org/project/mcp/2.0.0/).
[^mcprelease]: [MCP SDK 2.4.1 release and publisher metadata](https://pypi.org/project/mcp/2.4.1/).
[^hatchpypi]: [Hatchling 1.33.0 release metadata](https://pypi.org/project/hatchling/1.33.0/).
[^pwpypi]: [Playwright 1.66.1 release and publisher metadata](https://pypi.org/project/playwright/1.66.1/).
[^httpxpypi]: [HTTPX 0.29.0 release metadata](https://pypi.org/project/httpx/0.29.0/).
[^typerpypi]: [Typer 0.27.1 release metadata](https://pypi.org/project/typer/0.27.1/).
