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
- id: pypijson
  resource: https://pypi.org/pypi/mcp/2.4.1/json
  title: Example exact-version PyPI JSON release endpoint used by the report
- id: osvbatch
  resource: https://api.osv.dev/v1/querybatch
  title: OSV batch query endpoint recorded in the advisory report
- id: packagingpypi
  resource: https://pypi.org/project/packaging/26.4/
  title: Packaging 26.4 release metadata
- id: pathspecpypi
  resource: https://pypi.org/project/pathspec/1.1.1/
  title: Pathspec 1.1.1 release metadata
- id: pluggypypi
  resource: https://pypi.org/project/pluggy/1.7.0/
  title: Pluggy 1.7.0 release metadata
- id: tomlkitpypi
  resource: https://pypi.org/project/tomlkit/0.15.3/
  title: Tomlkit 0.15.3 release metadata
- id: trovepypi
  resource: https://pypi.org/project/trove-classifiers/2026.9.21.13/
  title: Trove Classifiers 2026.9.21.13 release metadata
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

Static baseline inspection and upstream documentation inform the decision. Observed probe: Linux x86_64, Python 3.13.5, uv 0.10.0, installed Playwright 1.57.0. The official installer dry-run with an isolated cache reported Chromium 1200 (143.0.7499.4), matching the installed package manifest; no binary was downloaded or launched. MCP and Hatchling were not installed in the probe environment. No project wheel, resolved graph, macOS ARM64/Python 3.14 run or protocol result is established.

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


### Continued packaging investigation — 2026-12-31

Source revision: integration commit `d34fadea77eb9e27bbaff86946cbc6627f7c3372`, tree `5e964be7e498b7eb8686481e18b0af4667d65fe6`. Results are experimental observations, not adopted pins or a support claim.

#### Resolution on the candidate target

Resolution environment: macOS 27.3.1 (26C91), ARM64, CPython 3.14.11, uv 0.14.0 (Homebrew). Each successful run used a fresh private cache, synthetic home/config/state/data/temp roots, an empty inherited environment except explicitly set paths and roots, the existing explicit interpreter, and the public PyPI index. There was no installation or build-hook execution in this wheel-only resolution phase. A temporary home and environment cleanup are not OS-level filesystem or egress isolation.

Resolver command (paths parameterized):

```sh
env -i PATH=/usr/bin:/bin HOME="$ROOT/home" \
  UV_CACHE_DIR="$CACHE" XDG_CONFIG_HOME="$ROOT/config" \
  XDG_STATE_HOME="$ROOT/state" XDG_DATA_HOME="$ROOT/data" \
  TMPDIR="$ROOT/tmp" "$UV" --no-config --no-python-downloads \
  pip compile --only-binary :all: --no-sources \
  --default-index https://pypi.org/simple --python "$PY" \
  --generate-hashes --emit-index-annotation "$INPUT" -o "$OUTPUT"
```

Inputs: historical runtime and candidate runtime as in the previous investigation, build input `hatchling`, and the flat combined candidate runtime plus all three engineering groups (same requirement lines as above; no extra duplicate dev requirement). These are platform-specific requirements exports, not a universal project lock or proof that the actual PEP 735 groups sync separately.

| Retained export | Exit (operator-reported) | Packages | Time | SHA-256 of original export |
| --- | ---: | ---: | --- | --- |
| baseline-runtime.txt | 0 | 38 | 1.74 s | `4e62f0f18f78f8e539bda393bc3d970a18590e339ffe2d41c8d27fffebde4044` |
| candidate-runtime.txt | 0 | 40 | 735 ms | `8ec85afaaba9404ef36def323e7a34a91b505120c5eb9b486c333a31b087faba` |
| build.txt | 0 | 6 | 206 ms | `6de434ff4961bc17c4185cc438bd671ab62e395b7da64366d1a1c52c8991f49e` |
| engineering.txt | 0 | 80 | 1.03 s | `4c630207564572af6ee1f977c18e0c9522767a18ffdc562f60becaf2bd87599a` |

All four retained resolver logs contain the exact respective export after the success summary. All 38 historical package versions are identical in the candidate; the only additions are Playwright 1.66.1 and greenlet 3.5.6. All 40 candidate runtime versions are identical in the combined graph. The build graph overlaps the engineering graph in packaging, pathspec, pluggy and tomlkit; the union contains 82 distinct normalized name/version pairs.

Exact observed inventory (not an install instruction; candidate = baseline + candidate additions, combined = candidate + engineering additions; build is separate):

```text
baseline:
annotated-doc==0.0.7 annotated-types==0.9.0 anyio==4.17.0 attrs==26.1.0
certifi==2026.11.20 cffi==2.1.1 click==8.5.1 cryptography==51.0.1
h11==0.16.0 httpcore==1.0.9 httpcore2==2.18.4 httpx==0.29.0 httpx2==2.18.4
idna==3.22 jsonschema==4.26.0 jsonschema-specifications==2025.9.1
markdown-it-py==4.4.0 mcp==2.4.1 mcp-types==2.4.1 mdurl==0.1.2
opentelemetry-api==1.46.2 pycparser==3.12 pydantic==2.14.4 pydantic-core==2.50.5
pygments==2.21.1 pyjwt==2.15.1 python-multipart==0.0.37 referencing==0.37.0
rich==15.0.0 rpds-py==2026.12.2 shellingham==1.5.4 sse-starlette==5.0.1
starlette==1.11.2 truststore==0.10.5 typer==0.35.0 typing-extensions==4.16.0
typing-inspection==0.4.5 uvicorn==0.58.0

candidate additions:
greenlet==3.5.6 playwright==1.66.1

engineering additions:
ast-serialize==0.13.1 boolean-py==5.0 cachecontrol==0.15.0 charset-normalizer==3.5.3
coverage==7.18.1 cyclonedx-python-lib==11.14.0 defusedxml==0.7.1 filelock==4.7.0
iniconfig==2.3.1 jinja2==3.1.6 librt==0.17.0 license-expression==30.4.4
markupsafe==3.0.4 msgpack==1.2.4 mypy==2.5.0 mypy-extensions==1.2.0
packageurl-python==0.17.6 packaging==26.4 pathspec==1.1.1 pip==26.3.1
pip-api==0.0.35 pip-audit==2.10.1 pip-requirements-parser==32.0.1 platformdirs==4.16.0
pluggy==1.7.0 py-serializable==2.2.0 pyparsing==3.3.4 pytest==9.2.0
pytest-socket==0.8.1 python-debian==1.2.0 python-magic==0.4.27 requests==2.34.2
reuse==6.3.0 ruamel-yaml==0.19.1 ruff==0.17.8 sortedcontainers==2.4.0
tomli==2.5.0 tomli-w==1.2.0 tomlkit==0.15.3 urllib3==2.8.1

build:
hatchling==1.33.0 packaging==26.4 pathspec==1.1.1 pluggy==1.7.0
tomlkit==0.15.3 trove-classifiers==2026.9.21.13
```

#### Release metadata, artifact and advisory evidence

The operator collected exact-version public PyPI JSON metadata on 2026-12-31 at 06:26:47 UTC and selected wheel bytes/static inspection plus OSV batch query evidence at 06:39:46 UTC.[^pypijson][^osvbatch] Rechecked all 82 identities against the four exports: each recorded resolver hash is present in the corresponding release listing, each selected wheel hash/name/size matches the listing and the relevant export hashes, selected wheels are not marked yanked, and their tags and recorded Python requirements match macOS ARM64/CPython 3.14.11 (15 platform-specific wheel candidates). Traversed the reported wheel Requires-Dist entries with target markers and requested extras: all four input sets reach exactly 38/40/6/80 pinned identities, respectively, with all active version requirements satisfied. No missing or excess identity in these flat graphs. No claim about other Python versions/platforms.

The operator report records 82/82 wheel archive/hash checks, 5,053 hashed RECORD entries, 155 detected license/notice files and 91,858,903 downloaded bytes; 82/82 OSV queries complete with zero affected release identities at collection time. This review independently rechecked the report chain, counts, identities and hash relationships, not the online queries. Direct byte-level reinspection covered eight dependency wheels (the six build wheels plus packageurl-python and pip-requirements-parser): 8/8 archive SHA-256 matches and 202 hashed RECORD entries verified, no symlinks or traversal paths, no .pth files. For the other 74, the artifact bytes are not retained in the reviewing environment; their static checks are operator-reported. No candidate runtime/engineering imports or installs. Zero reported advisories is not a security clearance, an independently verified attestation or the D08 complete applicable audit (pip-audit, native/vendor/browser and recurring checks still open).

Release metadata contains SPDX expressions for 53 identities, older license metadata/classifiers for 29. Review mixed and vendored components, including REUSE 6.3.0 (Apache-2.0 AND CC0-1.0 AND CC-BY-SA-4.0 AND GPL-3.0-or-later; legacy metadata), python-debian 1.2.0 (GPL-2.0-or-later), certifi (MPL-2.0), HTTPX2 (BSD-3-Clause AND MIT), Typer's embedded components, native Python extensions, Playwright's driver and browser, and libmagic required by python-magic. MCP/mcp-types point to the official Python SDK repository; httpx2/httpcore2 point to the Pydantic HTTPX2 repository. Metadata URLs alone do not authenticate publishers. OpenTelemetry API is a transitive MCP dependency; verify no exporters, unintended instrumentation or telemetry egress in the installed interface tests. Do not equate an API dependency with observed telemetry.

Direct license inspection found MIT license text/SPDX notices in packageurl-python 0.17.6 source files, and `pip_requirements_parser-32.0.1.dist-info/mit.LICENSE` in pip-requirements-parser 32.0.1. The latter also has `packaging_legacy_version.py` with BSD-2-Clause OR Apache-2.0 notice referencing a separate license file not present in the wheel; verify the full upstream notices and distribution obligations before adoption. The initial automated inventory omitted these notices; license clearance remains open. Advertised publisher provenance has not been cryptographically validated. Retain the complete inventories for further review; no package version is approved for routine execution by this evidence alone.

#### Bounded Linux build

The source snapshot (39 regular tracked files) matched every Git blob hash and the tree of the recorded revision. The baseline and candidate manifest bytes match the SHA-256 values in the previous phase. No engineering group manifest was built. The six build-only wheels were rechecked directly against the retained release/solver hashes and internal RECORD digests. The pre-existing release and artifact reports (06:26 and 06:39 UTC) record project URLs, metadata, selected hashes, license/notice inventory, static wheel inspection and the dated OSV queries before the original build. The original build script records exact inventory validation before Hatchling import. Earlier release-page and publisher-metadata checks were reported; contemporaneous full source/capability review and separate publisher/attestation approval are not evidenced. The build toolchain actually used:

| Build package | Version | Wheel SHA-256 (py3-none-any) |
| --- | --- | --- |
| Hatchling | 1.33.0 | `415290b84f464d2884303fca8974d38e7b85579069fab02a15db0828fbb1446d` |
| Packaging | 26.4 | `81383611a09c1bc0b08b76e0fd5829d7c6824c65b27a6aee339da133f4233ea2` |
| Pathspec | 1.1.1 | `a00ce642f577bf7f473932318056212bc4f8bfdf53128c78bbd5af0b9b20b189` |
| Pluggy | 1.7.0 | `7dd7b0d8832ba3cb632c306926ded123429211b83641b35dc5c41ad2d34f9bec` |
| Tomlkit | 0.15.3 | `a83ce6de3b648e68dd9b50aabadad749ba823eb58b1d026f3c0a283c4767a9c1` |
| Trove Classifiers | 2026.9.21.13 | `8b1ff4f9c191b1040b71c37f1e445ab99732911e3cd91de52838453a854d7a17` |

Linux x86_64, CPython 3.13.5, direct PEP 517 Hatchling build_wheel with six extracted build-only wheels on an explicit read-only dependency path; verified the exact distribution inventory before importing Hatchling. A private minimal chroot jail with copied interpreter/libraries, no host mounts, separate user/network/mount/IPC/PID namespaces and synthetic home/XDG roots. The reviewed source trees and dependencies were staged read-only to the executing UID, scratch output separately writable. The recorded launcher used `timeout -k 2 65`, `env -i`, `unshare -U --map-users=0:0:65536 --map-groups=0:0:65536 -nmipf --kill-child --root "$R/jail" --wd /work`, and `setpriv --reuid=65534 --regid=65534 --clear-groups --bounding-set=-all --inh-caps=-all --ambient-caps=-all --no-new-privs`. Python ran with `-I -S`; the child environment was explicitly replaced. The build script bounded core dumps, CPU time (30 s), file size (16 MiB) and open file descriptors (128).

In the original build, the build process directly asserted its UID/eUID (65534), then invoked a separate probe subprocess before setting resource limits and importing Hatchling. That probe process and its own child checked UID/GID 65534, empty supplementary groups, zero effective/permitted/inheritable/bounding capabilities, no_new_privs, denied new user namespace and chroot, absent external filesystem canary and host roots (/mnt/data, /proc, /sys, /dev, /root and host Python environment), no extra file descriptors 3–255, loopback-only network interfaces, IPv4 TCP to 192.0.2.1:443 (ENETUNREACH 101), and IPv6 TCP to 2001:db8::1:443 (EADDRNOTAVAIL 99). Both probes passed. The launcher controls applied to the build process and descendants, but the original full checks did not execute directly in the build process itself. These are bounded negative tests, not a proof of universal confinement. Retained launcher, build/probe scripts, tool hashes and log are in the build report. No package installer, runtime/engineering package execution, project import, browser operation or WISO call.

The original isolated process executed three build_wheel calls in order (baseline, candidate, candidate repeat), overall exit 0. Direct inspection of the original outputs confirmed: each output has 12 files, 11 hashed RECORD entries, seven source files and the original MIT license unchanged. The two candidate artifacts are byte-identical (same process/environment, not independent clean-room reproducibility).

| Output (wiso_steuer_mcp-0.1.0-py3-none-any.whl) | Bytes | SHA-256 |
| --- | ---: | --- |
| Baseline | 47083 | `b8b788946aaea2a86142d91b1c24f54db7fe9460fdebf3db59fcc6eac9675cd3` |
| Candidate | 47083 | `380b0a2757f612db0de7c20c9e8fdb31caee1a25bf2107de6d15e604aed47747` |
| Candidate repeat | 47083 | `380b0a2757f612db0de7c20c9e8fdb31caee1a25bf2107de6d15e604aed47747` |

Only METADATA and RECORD differ between baseline and candidate. Name/version, Python >=3.12, both existing console scripts, auth/dev extra names and dev pytest requirement preserved. Candidate requires httpx>=0.27, mcp>=2.0.0,<3, playwright>=1.44 and typer>=0.12 directly; auth extra no longer adds dependencies. The pure-Python wheel tag does not establish runtime portability. No sdist, uv build, actual locked group sync, installed interface, target-platform build/run, browser smoke, regression suite or protocol gate passed.

#### Evidence archive inventory

Private evidence archives (SHA-256 identifies exact bytes). Verified 22 internal file digests (13 resolver files, two metadata/artifact JSON reports and seven build-report files), seven report-to-input archive links, source tree, three original output hashes and eight dependency wheel hashes. Retain the originals in controlled storage.

| Evidence archive | SHA-256 |
| --- | --- |
| packaging-evidence.zip | `057758270144e139f69f533dcb7c9a2ad8e1318b6ecd8375ffa884691241421d` |
| packaging-metadata-evidence.zip | `3a50cd232e788b8098c00430c5ce271be51b2340668f139a4c97cd0a6dadf60c` |
| packaging-artifact-evidence.zip | `2dd88c5404efa33be8be6a2a46a3e3d1268f9e9db4a07e5e3b2463676556a99f` |
| build-review.zip | `e93af63a019da0c9048031239229c37afa1a1541bdbe5d6e3304c5cd54848cd4` |
| Source ZIP of d34fade (exact Git tree above) | `a0bbe74ddbc8b30ba2d0cd69addc048bfcc00d55a8412bc6852a477ed55f5644` |
| packaging-build-evidence.zip | `3aaa2a65bd553b900344f72637f03648e935a9be37865374c1de717f99c245e8` |

#### Independent build repeat — 2026-12-31

The original build archive contains reports and scripts, not wheel bytes. A new isolated build used the verified source snapshot, both exact manifest inputs and the same six dependency wheels; all six original archive digests and internal checksum manifests matched. The retained wheels are byte-identical reproductions of the original outputs.

Pre-execution checks for the repeat: exact wheel SHA-256 values match the retained resolver, release and artifact reports and separately retrieved exact-version PyPI release pages on 2026-12-31. All six wheel RECORD tables (177 hashed entries), safe regular archive paths, absence of native library extensions, .pth startup files and wheel .data relocation paths, and license-file presence/digests checked without importing the packages. The actual METADATA dependency closure on Linux CPython 3.13.5 is exactly the six build dependencies (no additional extras; Hatchling's tomli marker inactive). The retained six OSV entries were complete and empty at the earlier collection time; no fresh advisory query. The original source and candidate manifest specify a fixed Hatchling backend, static project metadata and one wheel package selection, with no configured custom build hook/plugin or dynamic project metadata. Parsed all Python files in the six wheels and recorded selected subprocess, dynamic evaluation and import call sites for capability triage: Hatchling includes binary/CLI subprocess paths and code-based version evaluation, packaging includes platform/subprocess and dynamic import paths, and pluggy enables plugin dispatch. These capabilities are reasons for confinement; the bounded build does not request those optional build paths or load unreviewed external plugins. Static triage is not a full source-to-wheel audit or proof of absence of malicious behavior.

Exact selected-release origin observations (PyPI's advertised GitHub publishing identity/commit for five wheels, not independently verified cryptographic attestations; Tomlkit lists a project repository but no release provenance). License labels reflect the included license texts; their presence and hashes were verified before execution. Full distribution obligations remain open.

| Release | Advertised publishing repository and commit, or project repository only | Included license |
| --- | --- | --- |
| Hatchling 1.33.0[^hatchpypi] | pypa/hatch @ `c93b5427189f68a1f113b7f282b5ad11cecf00f0` | MIT |
| Packaging 26.4[^packagingpypi] | pypa/packaging @ `8fb1b46edad14e6fa2f0af581d65d7567f70e3b0` | Apache-2.0 OR BSD-2-Clause |
| Pathspec 1.1.1[^pathspecpypi] | cpburnz/python-pathspec @ `ecf71a99ca739479d450b9830f43416ea0c519c7` | MPL-2.0 |
| Pluggy 1.7.0[^pluggypypi] | pytest-dev/pluggy @ `4c7f6365f2dde09c11e72db67d0f615231d64c19` | MIT |
| Tomlkit 0.15.3[^tomlkitpypi] | python-poetry/tomlkit (project metadata only; no advertised release provenance) | MIT |
| Trove Classifiers 2026.9.21.13[^trovepypi] | pypa/trove-classifiers @ `bc832553ebe6114e7682f09bc59bda6552da37cd` | Apache-2.0 |

The bounded repeat used the same Linux x86_64 / CPython 3.13.5 and exact verified Python/setpriv executable digests as the original report, a new minimal jail, read-only staged source/dependencies, no host mounts, the same namespace/privilege launcher and synthetic roots described above, and stdin from /dev/null. A separate probe-only invocation exited 0. In the actual repeat build script, the probe body was then executed **directly in the build process** and in its child before importing Hatchling, using the original UID/GID/capability/no-new-privs, filesystem, descriptor and network tests. Both passed (IPv4 ENETUNREACH 101; IPv6 EADDRNOTAVAIL 99); explicit read-only source/dependency and writable output checks passed. Resource limits and exact build dependency inventory checks were retained. One new isolated process performed all three build_wheel calls; exit 0. All three new wheels have the exact byte lengths and SHA-256 values in the original output table; every internal file digest matches the original JSON and all 33 hashed RECORD rows validate. The baseline/candidate distinction is still confined to METADATA and RECORD. No runtime or engineering installs/imports, browser execution, project import, new advisory query or WISO call. This establishes repeatability in the observed Linux environment and improved bounded process-isolation evidence, not universal confinement or macOS build/install evidence.

Private follow-up archive `packaging-spike-private-evidence.zip`, SHA-256 `a038a2b4907f53e3b709c35dca4167fd0f73628ff90ce5add057fd2611ddd122`, 1,239,374 bytes, 21 members covered by SHA256SUMS (all rechecked after archive creation), plus the checksum manifest. It contains the six unchanged original evidence ZIPs (including the eight dependency wheels nested in build-review.zip), the two original metadata/artifact-check scripts, the actual three reproduced project wheels under reproduced-wheels/{baseline,candidate,candidate-repeat}/, the new staging/review, launcher, probe and build scripts, prebuild review JSON, probe/build logs, exit code and output verification JSON, and a README. Script SHA-256: metadata checker `0b8cab8599a31664879830f3817bb85528a30717850e7645eeaa17ab65265884`; artifact checker `72567366ae331975e902766856c89540551f822def632c11012ad5edb2fa6ff3`. Retain in controlled storage; temporary attachment availability is not a durable archive. The wheels are experimental, not approved for installation or release.

Neither the original build nor this bounded repeat supplies independent cryptographic publisher verification, a full provenance/capability/license review or the target-platform execution gate. Resolve Tomlkit's missing advertised provenance with reviewed alternate origin evidence and complete the applicable D08 review before routine dependency execution or the target build. The other 74 dependency wheels remain report-based in the private bundle.

**Resolution succeeded for the four observed target-platform inputs; the packaging investigation is not closed.** Review exact artifact origin/attestations, license and bundled/native/vendor components, tool versions and the outstanding notice findings. Establish target-platform isolation before executing build/test code; verify target build and actual reviewed lock/build/consumer constraints, group provisioning and the applicable foundation checks. Subsequent installed CLI/MCP/browser/protocol verification remains subject to D01, [D02](d02-local-interface-contracts.md) and D08, including the preproduction deny boundary. No real credentials or live WISO calls. Do not promote the experimental manifest or treat flat requirements exports as the accepted lock; no product implementation, platform support, release, or engineering foundation authorization follows from these partial results.


#### Static GitHub CI evidence — 2026-12-31

The separately authorized artifact phase was executed on a dedicated topic branch from integration commit `20f55d2cba057377a0467396e5237bdb78fda967`. [Spike evidence, run 52966575560, job 163992019639](https://github.com/ottnorml/patrickwerz_wiso-steuer-web-mcp/actions/runs/52966575560/job/163992019639) completed successfully on the exact [investigation commit `c28793fb2b818b74a108da281d52e1414cdeaf1b`](https://github.com/ottnorml/patrickwerz_wiso-steuer-web-mcp/commit/c28793fb2b818b74a108da281d52e1414cdeaf1b). This is an experimental static-data check, not an independently enforced D08 quality gate or a target-platform execution result.

The workflow used an ephemeral Ubuntu 24.04 GitHub-hosted runner (reported Linux x86_64, glibc 2.39, CPython 3.12.3, interpreter SHA-256 `e50d468e8b0adfb05733f5b87b3cff34829c4a8c1aea50c865aa8bdfe4bb150f`), read-only contents permission, checkout action pinned to `3d3c42e5aac5ba805825da76410c181273ba90b1` with credential persistence disabled, a fresh synthetic home and a sanitized environment. Command: `/usr/bin/python3 -I -S .github/spikes/t03-static.py .github/spikes/t03-wheels.txt` under `env -i` with explicit PATH, HOME, TMPDIR and locale. No application import, dependency installation, package/build hook, browser execution, private archive upload or WISO call. The collector used the standard library, HTTPS with TLS verification, no proxy or redirect handling, exact public PyPI release and artifact destinations, response/archive bounds and read-only in-memory ZIP inspection. It ran synthetic positive, unsafe-path and corrupt-RECORD cases before public retrieval. The runner was not a demonstrated macOS or OS-level no-egress sandbox; no unreviewed package code was executed.

The public-only input projection (filename, expected SHA-256, byte length, fetch/retained) had SHA-256 `00737c780d331fee7a78b4f158f63c581b681442f6446fee56cfedcb0d153f7d` and Git blob `a114b19b316630faa8faed1907489f507fe70b01`, matching the retained inventory. A separate review of the completed job's structured records reconciled all 82 unique filenames, hashes, sizes, metadata and fetch/retained results against that exact input with no mismatches.

| Check | Observed result |
| --- | --- |
| Exact release listings | 82/82 matched expected selected filename, size, digest and non-yanked wheel status |
| Previously unavailable wheels | 74/74 (91,413,571 bytes) retrieved and independently inspected against the expected SHA-256 |
| New RECORD validation | 4,851 hashed rows, full file coverage; combined with 202 retained checks, 5,053 rows over 82 selected wheels |
| License/notice candidates | 163 paths in the 74 wheels using the broader detector; includes source files and duplicate notices, not 163 verified license texts |
| Native or executable candidates | 18 wheels; includes executable scripts as well as native binaries |
| Startup paths | One detected: Coverage.py `a1_coverage.pth` |
| PyPI Integrity API | 53 provenance documents retrieved, digests and bundle counts logged; 29 exact-file requests returned HTTP 404; no other retrieval errors |
| Cryptographic provenance | 0 verified; no verifier or trust-root validation executed |

All 29 no-document identities (versions as in the exact inventory above): annotated-doc, boolean-py, cffi, defusedxml, greenlet, h11, httpcore, httpx, license-expression, mdurl, mypy, mypy-extensions, opentelemetry-api, packageurl-python, pip-requirements-parser, pycparser, pydantic-core, pygments, pyparsing, python-debian, python-magic, reuse, rich, ruamel-yaml, ruff, shellingham, sortedcontainers, tomli-w, tomlkit. A 404 is an unavailable attestation at this observation time, not evidence of malicious or unauthentic publishing. Alternative origin evidence remains necessary where applicable. The five advertised build publishers (all except Tomlkit) also returned provenance documents. The retrieved documents and wheel byte streams were transient runner inputs, not retained as downloadable artifacts; the run records bounded structured findings, not raw package contents. Do not equate retrieval or a green CI result with independent authentication, a complete source/capability audit or license clearance. The run log is subject to GitHub retention.

Focused follow-up findings:

- Tomlkit: compared 13 package files and the MIT license from the retained wheel with the exact Git blobs at [release revision `d2aa305673a01eafd0edda54ef07ebcb8902f4d4`](https://github.com/python-poetry/tomlkit/tree/d2aa305673a01eafd0edda54ef07ebcb8902f4d4); all 14 match. This is partial alternative origin evidence, not a reproduced wheel or publisher authentication. The retained pip-requirements-parser wheel's two Python modules and MIT license likewise match three blobs at [release revision `c009a483a899f0b39b474be434ef5c9cf7fe0a41`](https://github.com/aboutcode-org/pip-requirements-parser/tree/c009a483a899f0b39b474be434ef5c9cf7fe0a41); its vendored packaging license annex remains unresolved.
- MCP/mcp-types and HTTPX2/HTTPCore2 source manifests and published workflow definitions were inspected at the advertised immutable [SDK revision](https://github.com/modelcontextprotocol/python-sdk/tree/8472c8a24364fe3015cae5948de5f58904edd708) and [HTTPX2 revision](https://github.com/pydantic/httpx2/tree/f670ab0a5c6bf4a1485294497704d03d8cb6f8d6). HTTPX2's publishing workflow references some actions by mutable version tags. This is a build-trust limitation, not evidence of tampering. All four selected wheels passed the static checks and have retrieved but unverified provenance.
- Coverage.py 7.18.1 contains `a1_coverage.pth` (205 bytes, SHA-256 `ef2ed06d19867ec669c09a804060666a9cd5e383af0a9d11aa2de79b77d448e8`). The upstream release's [setup.py](https://github.com/coveragepy/coveragepy/blob/5e23de7c3db27eaead6e140f96b8f6e6d4a3c6c7/setup.py) generates it from [coverage/pth_file.py](https://github.com/coveragepy/coveragepy/blob/5e23de7c3db27eaead6e140f96b8f6e6d4a3c6c7/coverage/pth_file.py). Independently reproduced just the text transformation (comment removal, indentation normalization, repr and wrapper), without executing the source or generated hook; the size and SHA-256 match. The generated startup code invokes coverage when COVERAGE_PROCESS_START or COVERAGE_PROCESS_CONFIG is set. This requires review of startup behavior and sanitization before even ordinary interpreter startup in the provisioned engineering environment; not full capability clearance.
- The python-debian wheel exposes GPL-2.0-or-later in METADATA, but only `debian/copyright.py` was identified by the notice detector, not a standalone GPL text. The exact upstream license obligations remain open. REUSE contains the expected mixed-license text files; Typer includes a separate vendored Click license. The exact [pip vendor inventory](https://github.com/pypa/pip/blob/b95c41a579e8dd1cbe06fd2ecd290599acd77d08/src/pip/_vendor/vendor.txt) includes versions distinct from the resolved graph (e.g. setuptools 70.3.0, packaging 26.3, urllib3 2.8.0, certifi 2026.10.23); the wheel includes six distlib Windows executables. These require component-level review rather than relying on the outer pip package identity.
- Playwright's selected wheel contains the bundled Node binary (147,683,328 bytes, SHA-256 `7bc30ef77e903a8c55b5a37593066215598f18069d0f054d4b90db5011749470`), WebP codec WASM (565,369 bytes, SHA-256 `164cd9583a3e4d081f767d3b41ff0a730443dc7535fcc5caff83561463384b79`) and driver/vendor notices. The advertised [Python source revision](https://github.com/microsoft/playwright-python/tree/fd003768bd6f407ff2a9b9625df072d759031af7) pins Node 26.15.1 and driver `4222ebe7f99e30789ee65f29b14ac9f29f7ff9bd`; its [browser manifest](https://github.com/microsoft/playwright/blob/4222ebe7f99e30789ee65f29b14ac9f29f7ff9bd/packages/playwright-core/browsers.json) specifies Chromium 1260 (161.0.8219.4) and FFmpeg 1013. Source pins are not verified native/vendor binary identities or browser-install evidence.

The temporary collector, input and workflow are not part of the proposed integration tree; their exact revision and run remain the investigation record. Subsequent spikes may reuse the same workflow path/name without creating a separate workflow per experiment. No recurring checks, pip-audit, new OSV query, native/vendor advisory audit, project lock or target build/install was performed by this run. Before proceeding, finish the independent attestation verifier/dependency/trust-root review and cryptographic verification (including expected subject, publisher/workflow and source commit, not just repository), alternative origins, license obligations, bundled/native component review and applicable current advisory evidence. Then establish the required target-process isolation and execute only the separately authorized scope. **The resolution gate remains open.** No engineering foundation, product behavior or release is approved by these results.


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
[^pypijson]: [Exact-version PyPI JSON release endpoint (MCP 2.4.1 example)](https://pypi.org/pypi/mcp/2.4.1/json).
[^osvbatch]: [OSV batch query endpoint](https://api.osv.dev/v1/querybatch).
[^packagingpypi]: [Packaging 26.4 release metadata](https://pypi.org/project/packaging/26.4/).
[^pathspecpypi]: [Pathspec 1.1.1 release metadata](https://pypi.org/project/pathspec/1.1.1/).
[^pluggypypi]: [Pluggy 1.7.0 release metadata](https://pypi.org/project/pluggy/1.7.0/).
[^tomlkitpypi]: [Tomlkit 0.15.3 release metadata](https://pypi.org/project/tomlkit/0.15.3/).
[^trovepypi]: [Trove Classifiers 2026.9.21.13 release metadata](https://pypi.org/project/trove-classifiers/2026.9.21.13/).
