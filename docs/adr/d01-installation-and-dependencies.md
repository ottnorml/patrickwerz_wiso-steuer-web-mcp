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

Explicit design amendment approval: 2026-12-31, owner-approved proposal revision `0174eacccf839290f0b9dd629f2cd07df2323879` (PR #10), reviewed against integration revision `20f55d2cba057377a0467396e5237bdb78fda967`. Previous design approval: 2026-12-31, reviewed revision `18e99fed56832129ba7c2f9ea2867d47c3e355dc`. The amendment is not integrated until the separately authorized merge; it does not approve execution, close an evidence gate, or permit live use. R01, R02, R05, R12, R14, R15; A01, A02, A05, A12, A14, A15.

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
- After approval of this decision, the local interface contract and the engineering toolchain, a bounded packaging spike evaluates the historical manifest separately from the proposed dependency shape (standard Playwright, empty auth extra, candidate MCP major boundary). Record the manifest diff, Python/platform, uv version, resolved runtime/build graph, actual build inputs and blockers; build and inspect the candidate wheel in an isolated synthetic home with no production credentials or WISO access. Permit only reviewed package/artifact sources for resolution; do not distribute or exercise the historical live paths. Resolve the open dependency-resolution gate with that evidence before product implementation. Only the reviewed target shape can underpin its development lock and consumer constraints; a successful baseline build is not proof of the target. Apply the stage-specific, risk-based review in [D08](d08-engineering-toolchain.md) to licenses, transitive packages, browser revisions and provenance. Do not ship an invented lock or accept a resolver mismatch as success.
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

### Resolution gate scope

For the isolated engineering and synthetic product slices, require actual evidence of the selected target manifest and complete marker-selected graph, fixed reviewed artifact identities and digests, a clean candidate build with inspected metadata, and the applicable pre-execution supply-chain review and demonstrated process/descendant isolation in [D08](d08-engineering-toolchain.md). Record the exact graph/platform and unresolved findings. The already observed macOS ARM64/Python 3.14 candidate resolution may be reused after reconciliation and freshness review. A separately reviewed and pinned Linux CI graph may establish the isolated engineering build and test environment when target execution is unavailable; do not assume macOS wheels are runnable on Linux or substitute a Linux graph for target resolution. Reconcile platform-specific differences and obtain explicit owner approval of this bounded stage. Complete the applicable engineering foundation checks before product implementation, retain the shared default-deny gate, and distinguish unverified install/browser/platform combinations from supported ones. Actual macOS ARM64/Python 3.14 installed-artifact and applicable browser evidence remain mandatory before claiming that target supported or enabling normal use on it. No use of real credentials, session state, tax data or WISO requests is authorized by the resolution gate. No release without the separate applicable evidence and approval.

## Consequences

Standard CLI/MCP installations include Playwright even for read-only users; only explicit setup downloads a browser. A compatible new Playwright version may require another browser revision. Keep both versions when an existing cache is shared. A reproducibility claim requires the actual resolved graph, build inputs, platform and browser revision, not just commands.

## Confirmation

Static baseline inspection and upstream documentation inform the decision. Observed probe: Linux x86_64, Python 3.13.5, uv 0.10.0, installed Playwright 1.57.0. The official installer dry-run with an isolated cache reported Chromium 1200 (143.0.7499.4), matching the installed package manifest; no binary was downloaded or launched. MCP and Hatchling were not installed in the probe environment. No project wheel, resolved graph, macOS ARM64/Python 3.14 run or protocol result is established.

After engineering toolchain approval, close the resolution gate using actual candidate spike evidence, then complete the engineering foundation checks, including a clean locked build and inspected wheel. Actual uvx/tool/wheel installation and both entry points outside a checkout, with the auth compatibility extra and isolated browser smoke, complete the applicable A01/A02/A05 gates in the installed CLI and protocol slices. Keep macOS ARM64/Python 3.14 as the first intended user target; a reviewed Linux CI graph can support the bounded isolated engineering stage described above, not a macOS support claim. Additional combinations require their own A14 evidence. Design acceptance does not establish dependency resolution or platform support. Product implementation remains blocked until the applicable resolution and engineering foundation gates are satisfied.

### Bounded packaging investigation — 2026-12-31

The following dated investigation records preserve evidence and the review position at the time of each run. Historical next-step and gate wording does not supersede the current Decision, Resolution gate scope or [D08](d08-engineering-toolchain.md). The optional standalone verifier remains unadopted; its recorded findings and execution blockers are unchanged. Apply the current stage-specific requirements, and record actual applicable evidence and explicit approvals before proceeding.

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



#### Provenance claim review and verifier bootstrap — 2026-12-31

Review of the first CI run independently regenerated the exact 82-row manifest projection from the retained inventory; SHA-256 and Git blob match the values above. A compact, nonsecret per-wheel receipt was derived from the completed job's 82 structured rows (filename, newly verified RECORD count, notice/native/startup candidate counts, provenance response SHA-256 or 404). Its UTF-8 TSV SHA-256 is `6202598d5fc2cc9540e1ac07d3c4052b699390ef5af396853ceba51cb13d74fb` (7,513 bytes, including header and final newline); a separately transcribed copy was checked byte-for-byte by matching this digest. The eight retained wheels have no repeated inspection counts. This projection is not a raw log, complete member inventory or independently retained provenance archive. Preserve private evidence separately; if the full CI logs expire, the receipt alone cannot recover the detailed member findings.

[Spike evidence, run 52969391744, job 164001348587](https://github.com/ottnorml/patrickwerz_wiso-steuer-web-mcp/actions/runs/52969391744/job/164001348587), on [investigation revision `fe82f50f24c8002518ab455f3a99ec42bd56f20e`](https://github.com/ottnorml/patrickwerz_wiso-steuer-web-mcp/commit/fe82f50f24c8002518ab455f3a99ec42bd56f20e), completed successfully using the same stable workflow identity and read-only/sanitized Linux runner pattern (Python 3.12.3 and interpreter hash as above). The input JSON SHA-256 was `61cc9d1b3eefb3ed18e4fb9eb048e49836ad31c2dbe4ba22ebdfe191628ff381`. Only the five prioritized PyPI provenance documents were retrieved again for a new check; no wheel download or package execution. The standard-library collector required exact previously observed provenance digests, duplicate-free JSON, single bundle/attestation, expected publish predicate and exact subject filename/SHA-256. A bounded structural DER reader extracted specific Fulcio X.509 extension values (not a general certificate validator). Positive fixtures and five negative cases (truncated DER, duplicate JSON key, mismatched subject digest, source commit, workflow) passed. All five documents matched the independently specified issuer, repository, workflow path and source commit expectations, with one transparency entry each. A subsequent log/manifest comparison confirmed all five results.

| Selected file | Provenance JSON SHA-256 | Decoded statement SHA-256 | Leaf certificate DER SHA-256 |
| --- | --- | --- | --- |
| `mcp-2.4.1-py3-none-any.whl` | `480a661e1c13dcad79a34829c7b80db99ec7a97d19f965eb565d27d0e905f837` | `eefc120a5da9cd5c6b4cea14c4951d1291932a38de82a2c35d11bb48f7c7f484` | `9b73e030a2c43fc5702f3e554c801a8b55285a44f3081822f2e80bdd1a9f2c5e` |
| `mcp_types-2.4.1-py3-none-any.whl` | `c79acd9187c9f52ab6468bd789338a9563e286bcb13baad2e27da446f7237311` | `bf2f1a95a25bd86a51a8c65f6bde1d9f558ac209a6cbfe68e4a521c93c15635e` | `9b73e030a2c43fc5702f3e554c801a8b55285a44f3081822f2e80bdd1a9f2c5e` |
| `httpx2-2.18.4-py3-none-any.whl` | `274eeda4c83976aa351401b40584b857a15e0842035b921b9c63aed89449c042` | `ff70880df09fd656add533f153cdec4c5cafa175ac209edb3c437ee8cb909b67` | `eeba0b98afab3c76428158b2c25910b4595d6456994cbbb467f7d48c0c8b0d19` |
| `httpcore2-2.18.4-py3-none-any.whl` | `0141fa484a93e155530bcb0ce88b2017f3d6b3c434e270a96c43791d83d3b12f` | `c3024e94153a2a9ca79e2aa2bccf132e8312b9016e0ce7314323a6c89faccb49` | `eeba0b98afab3c76428158b2c25910b4595d6456994cbbb467f7d48c0c8b0d19` |
| `playwright-1.66.1-py3-none-macosx_11_0_arm64.whl` | `85f7902ef2eabcb49d3d41b60906cf34a3607385156277791f5bb18354ef0526` | `d7240a5ed56c5e05034918a87e2241d4082470d8f233b2da9a3ea391bdc7b0c5` | `94fb758b32da8545f162e2f68af72c0c321f7e31d1b049a5cfc760d5abf9911e` |

The SDK pair claims repository ID 862584018, tag v2.4.1 and the reviewed SDK commit; HTTPX2/HTTPCore2 claim ID 1235232619, tag v2.18.4 and the reviewed HTTPX2 commit; Playwright claims ID 276414382, tag v1.66.1 and the reviewed Python source commit. Build signer and config digests in all five certificates match the respective claimed source commits. These are **unverified certificate and statement contents**, not authenticated claims. Repository ID values are recorded observations, not independent identity approval. The check did not validate signature, certificate chain, transparency log, signing time, TUF or proof of building the wheel from the source. It does not replace a reviewed cryptographic verifier. The temporary collector and workflow are removed from the proposed integration tree again.

Verifier candidate review (not adopted project dependencies):

| Candidate | Immutable source revision | Published wheel SHA-256 (index observation only) |
| --- | --- | --- |
| [pypi-attestations 0.0.32](https://pypi.org/project/pypi-attestations/0.0.32/) | [`7951517b72588dd75973cf33d526bb0c620a81bd`](https://github.com/pypi/pypi-attestations/tree/7951517b72588dd75973cf33d526bb0c620a81bd) | `ec7bc5919783964a2b4605fc10e2167a2031daa1efbc04bfadc4a653cda480e6` |
| [sigstore 4.6.0](https://pypi.org/project/sigstore/4.6.0/) | [`c2e3f93e0cbc27afdc2a52ed002e16a164c03c48`](https://github.com/sigstore/sigstore-python/tree/c2e3f93e0cbc27afdc2a52ed002e16a164c03c48) | `df10bc2b87b821df0922405377305b875894e6ce6007175b3eddb3bcc9b23cfa` |

The exact source manifests both require Python >=3.11 and declare Apache-2.0 at the project level. pypi-attestations 0.0.32 (published November 23, 2026) supersedes the initially examined 0.0.31 as the candidate and requires sigstore >=4.6,<5. Its other direct requirements are cryptography >=47, packaging, pydantic >=2.10, rfc3986, sigstore-models and urllib3. Sigstore 4.6.0 (November 22, 2026) requires cryptography >=47, id >=1.1.0, pydantic >=2,<3, pyjwt >=2.1, rich >=13,<16, rfc8785 ~=0.1.2, rfc3161-client >=1.0.3,<1.1.0, sigstore-models ==0.0.6, sigstore-rekor-types ==0.0.18, tuf >=6,<8, urllib3 >=2,<3, securesystemslib[crypto] and platformdirs ~=4.2. These are source requirement ranges, not a resolved verifier closure; additional identities and platform-specific wheels require separate bounded review. Release workflow blobs are `bf838fed7091e93111036534a5ae7d4595f5e8b4` and `1a7145501978930444793fe00447d704707cf32a`; action pins do not establish fully pinned build inputs (pypi-attestations uses an unpinned build-tool upgrade). Both candidate wheels and provenance claims are public metadata only, not verified bytes. No additional verifier wheel fetched or installed, no dependency graph resolved, no verifier imported or executed.

Review of the exact source shows:

- [pypi-attestations CLI](https://github.com/pypi/pypi-attestations/blob/7951517b72588dd75973cf33d526bb0c620a81bd/src/pypi_attestations/_cli.py#L570) checks the expected repository argument but derives the publisher policy from the provided provenance document. [The implementation](https://github.com/pypi/pypi-attestations/blob/7951517b72588dd75973cf33d526bb0c620a81bd/src/pypi_attestations/_impl.py#L441) checks issuer/repository and a workflow URI constructed with the certificate's own source digest or ref; this does not independently pin our expected workflow or exact source commit. Its attestation verification checks the DSSE envelope, one subject and digest, and allowed predicate type. Require an independently reviewed nonempty expected bundle/predicate policy and an exact filename/digest check, plus a fixed issuer, repository, workflow, source-commit and relevant signer/config/ref policy using public verification interfaces (including Sigstore `OIDCSourceRepositoryDigest` and `OIDCBuildConfigURI`), not only the CLI's exit status. Reject wrong/missing/multiple subjects, empty/ambiguous attestations, wrong predicates, repos/workflows/commits, substituted certificates/bundles and tampered bytes. Do not select expected identity from the same untrusted provenance. Publish attestations do not themselves prove reproducible builds or dependency integrity.
- [Sigstore verifier](https://github.com/sigstore/sigstore-python/blob/c2e3f93e0cbc27afdc2a52ed002e16a164c03c48/sigstore/verify/verifier.py) checks verified signing time, Fulcio chain, SCT, signing-certificate policy, Rekor proof/checkpoint and inclusion promise as applicable, DSSE signature and log-entry consistency. Review exact artifact implementation and supporting dependencies before execution; test positive and tampered/expired/untrusted fixtures and negative network/filesystem isolation. [Policy classes](https://github.com/sigstore/sigstore-python/blob/c2e3f93e0cbc27afdc2a52ed002e16a164c03c48/sigstore/verify/policy.py) expose explicit expected OIDC extension values.
- [TrustUpdater](https://github.com/sigstore/sigstore-python/blob/c2e3f93e0cbc27afdc2a52ed002e16a164c03c48/sigstore/_internal/tuf.py) seeds embedded trust targets and uses platform-specific data/cache directories. Online mode refreshes TUF and checks cached targets; offline mode bypasses that verification and uses existing cached target bytes (source even labels them unverified). An offline flag alone therefore does not establish a trusted or fresh root. Independently validate the production TUF bootstrap and signed metadata chain with an explicitly reviewed verifier/environment, then freeze exact trusted root bytes in a fresh read-only isolated context, record all metadata digests/versions/expiry/key IDs and reject stale/altered roots. No inherited cache, staging, signing, OIDC token acquisition, browser or arbitrary network. Separate public trust-data provisioning from offline verification with actual process/descendant network denial.
- The candidate source embeds production TUF root v16 (Git blob `bc73a8b9bca114d357e4374324d78ec467080b6b`, expires 2027-04-22T19:27:31Z, root threshold 3 of 5), trusted_root.json (`effb0a19e6a0b3f69b3f0a2c72b5c2a02a0ddeea`, Fulcio, two Rekor logs, two CT logs and timestamp authority) and signing_config.v0.2.json (`beaadec8d8e704f29aea5a63c885e57c67802906`). [Production root v16](https://tuf-repo-cdn.sigstore.dev/16.root.json) displayed the same version, expiration, threshold and root key IDs; [production timestamp](https://tuf-repo-cdn.sigstore.dev/timestamp.json) displayed v876, snapshot v166, expires 2027-01-06T19:20:04Z at review time. This is a public structural observation only: not a byte or signature-verified TUF chain, not a trusted-root refresh, not verification of the candidate's embedded resources against a wheel.

Next bounded phase requires explicit authorization to acquire/review the separate verifier toolchain's additional exact public identities and trust metadata; no changes to the 82-identity target graph or D08 tooling. A metadata-only wheel-resolution phase must refuse build hooks and then inventory exact selected artifacts, licenses, provenance/capabilities and advisories for the verifier itself. Use an independently established trusted bootstrap rather than self-attesting the verifier with its own unreviewed trust roots. Only after the closure, trust roots, expected-identity policy and isolation have been reviewed may a separately authorized execution phase verify attestations. No cryptographic clearance, fresh full advisory audit, native license clearance or target isolation was established by this review. T02 resolution remains open.



#### Separate verifier closure and public trust-data inspection — 2026-12-31

The operator separately authorized acquisition and static review of the verifier toolchain and production TUF metadata, without execution of newly acquired packages or changes to the previously reviewed 82-identity target graph. Two runs used the existing stable workflow ID 475635054:

- [Run 52973669694, job 164015522196](https://github.com/ottnorml/patrickwerz_wiso-steuer-web-mcp/actions/runs/52973669694/job/164015522196), exact [revision `cb755148dbb9ad580e70caaf8f62ae3d748403a5`](https://github.com/ottnorml/patrickwerz_wiso-steuer-web-mcp/commit/cb755148dbb9ad580e70caaf8f62ae3d748403a5): TUF structure/hash-link checks completed; 22 wheels (12,270,817 bytes, 708 hashed RECORD rows) passed static checks. The closure stopped with `unapproved_dependency_identity`, because the selected sigstore-rekor-types requires pydantic[email] and its activated extra introduces email-validator. The failed run is retained as a meaningful fail-closed result.
- [Run 52973886965, job 164016244418](https://github.com/ottnorml/patrickwerz_wiso-steuer-web-mcp/actions/runs/52973886965/job/164016244418), exact [revision `be5c5aba8df0aae6b885cab46545109248e2cbee`](https://github.com/ottnorml/patrickwerz_wiso-steuer-web-mcp/commit/be5c5aba8df0aae6b885cab46545109248e2cbee): only seven remaining wheels downloaded (1,896,789 bytes, 638 hashed RECORD rows) after adding the two public identities email-validator and its dependency dnspython to the bounded allowlist. The preceding 22 receipts were reused, with compatibility, selected metadata and constraints reevaluated; TUF downloads were not repeated. The exact continuation input SHA-256 was `0be55f84453ffd8b82f79d7c6ba5993088cf1de3f7cf2877722aa9032ce9e32b`. This run succeeded. Separate review reconciled all 22 retained receipt fields, 29 selected identities and the logged closure/summary against the actual job records and continuation input without mismatch.

Both runs used a read-only contents token, pinned checkout with no credential persistence, ephemeral Ubuntu 24.04 GitHub-hosted runner, explicit synthetic home and `env -i`, system CPython 3.12.3 x86_64/glibc 2.39 under `-I -S` (interpreter SHA-256 as in the earlier runs). For PEP 440/508 and wheel tag interpretation the collector imported **pre-existing system packaging 24.0**, not any acquired wheel, from `/usr/lib/python3/dist-packages`; exact module hashes appear in both logs. This is a runner tool observation, not independent adoption of that toolchain. The collector preferred the existing target versions where compatible, otherwise selected a stable compatible wheel using the public release listings, with no backtracking on late conflicts. It required matching exact-version index metadata and downloaded wheel SHA-256, full RECORD coverage and metadata identity, safe regular archive members, allowed HTTPS hosts with redirects/proxies refused, and bounded byte/graph limits. It parsed actual METADATA and marker-selected requirements/extras, denied direct references and unapproved dependency identities, and checked all final accumulated constraints. Only `pydantic[email]` and `securesystemslib[crypto]` extras were activated. No sdist, wheel extraction, install, candidate module import, build hook, verifier execution, OIDC token acquisition, browser or WISO call. This is one consistent candidate closure, not an independently resolved/approved lock, complete capability audit or OS-level isolation proof.

**Verifier-only candidate inventory:** 29 normalized name/version pairs, 14,167,606 bytes and 1,346 hashed RECORD rows; 14 exact wheels overlap the original 82, three matching release identities select different Linux wheels (cryptography, cffi, pydantic-core), and 12 new release identities are verifier-only. 20 provenance documents were retrieved, nine returned exact-file 404, zero cryptographically verified. 40 notice candidates, no detected .pth/sitecustomize/usercustomize paths, and four native binaries plus one executable vendor test script. All exact release JSON responses reported empty vulnerability arrays; this is not an independent current OSV/pip-audit or native/vendor advisory check. These selections are not project dependencies and do not change D08's accepted tool scope. The following compact receipt is durable in D01 rather than depending solely on expiring GitHub logs; detailed per-member and dependency metadata are in the linked run records and the exact continuation input. A missing License-Expression is not an absent license; the expression alone does not clear obligations.

| Exact filename | Bytes | RECORD rows | Wheel SHA-256 | Provenance JSON SHA-256 or 404 | METADATA License-Expression |
| --- | ---: | ---: | --- | --- | --- |
| `annotated_types-0.9.0-py3-none-any.whl` | 13501 | 6 | `aaec44242fa1ca64010f6ee8b9f5c19108ad9d0ffed1bdf51a6676c639261ed0` | `67f63c3ebb482b241755abdc3d73c5a54a0e5a4996af346b3691de606e34722d` | MIT |
| `cffi-2.1.1-cp312-cp312-manylinux2014_x86_64.manylinux_2_17_x86_64.whl` | 221822 | 30 | `c1453022f490d2459a11819d83ad1d586e9ff65a12ac3e705ffebd46d3685dcf` | 404 | MIT-0 |
| `cryptography-51.0.1-cp311-abi3-manylinux_2_34_x86_64.whl` | 4922676 | 120 | `17805e0fa1d90997b0841d4091e7f96b333af9ad5807f6dfee3ea2e630f5ed54` | `4f59b730a2c5852408eac730dabac79b94f1ad7ab1b08fd1497cd0f2d5819ee2` | Apache-2.0 OR BSD-3-Clause |
| `dnspython-2.9.2-py3-none-any.whl` | 360455 | 165 | `af15f7d385a6ae2fb35a796fde2138004c8c42c7389090e2addc83e3b3340fd8` | `460619d41fa0a89e2b515ef537bfa105190f73c41110e21eb12fbba944991151` | ISC |
| `email_validator-2.4.0-py3-none-any.whl` | 36810 | 15 | `4454e41c4e1c6b6caee34a1dc71d5e736791562be8fd179b02e298f796522684` | 404 | not declared |
| `id-1.6.1-py3-none-any.whl` | 14689 | 9 | `f5ec41ed2629a508f5d0988eda142e190c9c6da971100612c4de9ad9f9b237ca` | `307ae6a10d1b8839ac51963e3a3e6fc6715418997819a2edf4512a7d28ef3dc7` | not declared |
| `idna-3.22-py3-none-any.whl` | 70668 | 15 | `31a31af1332d71003834bba75d6ace36b5c68932a27e803d745d3fb0e78988e4` | `00546b502eb2611f7e6cfeba47c3a5495e0beac296486cd83d565f69aabb409e` | BSD-3-Clause |
| `markdown_it_py-4.4.0-py3-none-any.whl` | 100181 | 73 | `54aabf22be5c222fb6267aa11bed4c616658c7cee1ba0dc9bd87a1e3258395ad` | `d68a69d950a1e856cf2540d5b2b4a8bc539ae1ce8c4d314256762ec2421af89b` | not declared |
| `mdurl-0.1.2-py3-none-any.whl` | 9979 | 10 | `84008a41e51615a49fc9966191ff91509e3c40b939176e643fd50a5c2196b8f8` | 404 | not declared |
| `packaging-26.4-py3-none-any.whl` | 140049 | 28 | `81383611a09c1bc0b08b76e0fd5829d7c6824c65b27a6aee339da133f4233ea2` | `763dd3ea51fdff6f7cff936b9c1093a433ea52d698e36a665a844b716c2cabf6` | Apache-2.0 OR BSD-2-Clause |
| `platformdirs-4.16.0-py3-none-any.whl` | 95660 | 21 | `b1e850499b77dd0c1d949a34c72f54efa964c59e66eb94bcc9ea05ceeb33dc18` | `d72bfe590657ebe295eb93085bc27f88588da3633e313f6962ed616b9eb4a89c` | MIT |
| `pycparser-3.12-py3-none-any.whl` | 62600 | 12 | `a076f3f489b39b43ed13563a1dafe42447445bec2e294154ec5c57fcdda4c85e` | 404 | BSD-3-Clause |
| `pydantic-2.14.4-py3-none-any.whl` | 494865 | 111 | `653a2ad9f6d8858529c77c72717d0ea991d6c6837fe683246b2f4b2bbfc3fadc` | `f1d4fbfd822418548ba7a29ee5cc7d1e8f641fbce8a9924f85e794afab496441` | MIT |
| `pydantic_core-2.50.5-cp312-cp312-manylinux2014_x86_64.manylinux_2_17_x86_64.whl` | 2264846 | 10 | `470bbc2495367f60d3ca849a8039e4c164701d10637e7743f4427d92651bdb6d` | 404 | MIT |
| `pygments-2.21.1-py3-none-any.whl` | 1256096 | 348 | `25abec17e464ad42ce80606a0f2f9d9097c59868e168ec41f28620c1d74f15e6` | 404 | BSD-2-Clause |
| `pyjwt-2.15.1-py3-none-any.whl` | 33860 | 18 | `42d59d631f7768a1028a64c7ff581a9bf7519804daf91fc5b6c56e30eec5e193` | `3773344886003a22345a90c97a2b72daf2c1445773b5991bf2309622a4974491` | MIT |
| `pypi_attestations-0.0.32-py3-none-any.whl` | 22703 | 10 | `ec7bc5919783964a2b4605fc10e2167a2031daa1efbc04bfadc4a653cda480e6` | `5266cee9e3d180effdcead902e535b39c14d227f819afc7226e3796316cba67d` | Apache-2.0 |
| `rfc3161_client-1.0.9-cp39-abi3-manylinux_2_17_x86_64.manylinux2014_x86_64.whl` | 2415566 | 13 | `fac3f440a507555e684dc5daba75e33dc08f0f45fdefa48448f19001233a6b21` | `ce01cdf68f6e01f8b31c7295199ea99ed13b43b44440e44db002f1fcaa97d080` | not declared |
| `rfc3986-2.0.0-py2.py3-none-any.whl` | 31326 | 17 | `50b1502b60e289cb37883f3dfd34532b8873c7de9f49bb546641ce9cbd256ebd` | 404 | not declared |
| `rfc8785-0.1.4-py3-none-any.whl` | 9240 | 6 | `520d690b448ecf0703691c76e1a34a24ddcd4fc5bc41d589cb7c58ec651bcd48` | 404 | not declared |
| `rich-15.0.0-py3-none-any.whl` | 310654 | 104 | `33bd4ef74232fb73fe9279a257718407f169c09b78a87ad3d296f548e27de0bb` | 404 | not declared |
| `securesystemslib-1.6.0-py3-none-any.whl` | 874777 | 48 | `1c1aa00f058f4851f038d409c8ca4a727db854a91f07ec3a0fa047bb93e43e0e` | `3078b200702325ba9f5cd37b68786982917a37c09928a5fad1560658e2082a39` | MIT |
| `sigstore-4.6.0-py3-none-any.whl` | 116700 | 41 | `df10bc2b87b821df0922405377305b875894e6ce6007175b3eddb3bcc9b23cfa` | `6c765d6339061b8386a95543c867c386abfbff27fab1d2bf93e8eeabd1db3053` | Apache-2.0 |
| `sigstore_models-0.0.6-py3-none-any.whl` | 13213 | 20 | `5201a68f4d7d0f8bec1e2f4378eb646b084c52609a4e31db8c385095fff68b2e` | `186652e8d9716013d9a873c3fe3ea9ca30d7c912cda5d7f216f6d073c1f74144` | not declared |
| `sigstore_rekor_types-0.0.18-py3-none-any.whl` | 20610 | 18 | `b62bf38c5b1a62bc0d7fe0ee51a0709e49311d137c7880c329882a8f4b2d1d78` | `be021c86fcfba6fea973bc66139d3804c7e39ba520b194ed832a7d0753103541` | not declared |
| `tuf-7.0.1-py3-none-any.whl` | 56253 | 25 | `d30434bda6e079ab303fb30d1b3006d939a10ca34783b1573d61cd9b802fa45c` | `94ac67468d44f3a136fb9bb411949f5526ccab292e296ebe63aa0f52922b08c6` | Apache-2.0 OR MIT |
| `typing_extensions-4.16.0-py3-none-any.whl` | 45571 | 4 | `481caa481374e813c1b176ada14e97f1f67a4539ce9cfeb3f350d78d6370c2e8` | `9ecac9fbc4d8ae992987c9cb12490672f82a57de80c26979771e921489ab96d6` | PSF-2.0 |
| `typing_inspection-0.4.5-py3-none-any.whl` | 14874 | 8 | `bc210535442b39e1bf2805e0c7a17dfd6a4ace760c84c7f7d16245d23a6b1c39` | `11761af16a7f43c43190fd7f73b358f563b66136b02f3f7ca40f5f48b568c48c` | MIT |
| `urllib3-2.8.1-py3-none-any.whl` | 137362 | 41 | `12e17a1ecf5a4b92c85b50e43c624b039033bf0ffadb98f77cd8e53fa57b0435` | `ef0928cd7632dfd56be82ce2b1db141df0580fc79d8e4fcda3a9b3bb8b51d460` | MIT |

**Focused origin/license/capability review:**

- New verifier release tags were resolved to immutable source commits: [python-tuf 7.0.1](https://github.com/theupdateframework/python-tuf/tree/49eb1da48c58cf0cbb0f2e490f7ad39fbd8c1f15), [securesystemslib 1.6.0](https://github.com/secure-systems-lab/securesystemslib/tree/040b9a93d50ebfb20aa2780035b9081950e06114), [rfc3161-client 1.0.9](https://github.com/trailofbits/rfc3161-client/tree/0b64b07260532624957e1dce2186a128c97de8aa), [rfc8785 0.1.4](https://github.com/trailofbits/rfc8785.py/tree/4d9b161f6054301d98d0566e813d020fb019ee10), [sigstore-models 0.0.6](https://github.com/astral-sh/sigstore-models/tree/37298a877cea18c487e7bb8dcee067b759a87b6c), [id 1.6.1](https://github.com/di/id/tree/4b37edb7db3b29aa2d147205a9466912ffd0c9b7), [rfc3986 2.0.0](https://github.com/python-hyper/rfc3986/tree/7a64092490c1b3c4f354b9b14d060fa758d66848), [email-validator 2.4.0](https://github.com/JoshData/python-email-validator/tree/97a88cb6474c05cf29f1f9e5e7033e67063a2358) and [dnspython 2.9.2](https://github.com/rthalley/dnspython/tree/854bedd6d641cb42785d26ca674ed2c0f20131e0). Exact sigstore-rekor-types release tag lookup did not succeed. Tags/metadata are preliminary source references, not verified build origin. The two root candidates retain the earlier reviewed source revisions and expected wheel hashes.
- Compared SHA-256 of exact upstream license files with the actual wheel member digests: rfc8785 Apache-2.0 license (blob `f433b1a53f5b830a205fd2df78e2b34974656c7b`), rfc3986 abbreviated Apache-2.0 notice (`72ce24cf02822ef81cd50905c094b5c7ac958df8`, 564 bytes, full license obligations still to review), email-validator Unlicense (`122e7a71fcd85a909f2321cda3d4b8495b913c80`), dnspython ISC (`390a726dceb02e67bae01849000eb44632f01703`), and securesystemslib's vendored Ed25519 CC0 text (`0e259d42c996742e9e3cba14c677129b2c1b6311`); all five byte matches. These checks do not establish full source correspondence for the three new releases without attestations (rfc3986, rfc8785, email-validator) or clear all license/vendor obligations. The six other 404 identities are also still subject to the applicable alternative-origin review.
- Four native members require exact component/build review: cryptography `cryptography/hazmat/bindings/_rust.abi3.so` (`a4293d463889c7d16c69908e36d32a3ee2c983cfe76eb24ff207bdf9a1a3d424`), rfc3161-client `rfc3161_client/_rust.abi3.so` (`cec5ada79a8754fbbf000fec318f8d54bc902029ea65cc31e720840a01930cf3`), cffi `_cffi_backend.cpython-312-x86_64-linux-gnu.so` (`9bc1d08072255a5ec2db10fc75df1dd9e73097a75cd9150cfe875ebd6712f17c`), pydantic-core `pydantic_core/_pydantic_core.cpython-312-x86_64-linux-gnu.so` (`5a4a3db332322933011ec4f09f465550a5688d0a57a96ddcfb9eef0818a9f9ed`). The [rfc3161-client source Cargo.lock](https://github.com/trailofbits/rfc3161-client/blob/0b64b07260532624957e1dce2186a128c97de8aa/Cargo.lock) (blob `b172fcff46f9ae6cbc852026c794e70be64b5f0f`) identifies cryptography-x509 0.50.1 from commit `ffde75a2b594822c740a2e4748b56c00548302bf`, asn1 0.24.1, openssl 0.10.81, openssl-sys 0.9.117 and pyo3 0.29.2, distinct from the Python cryptography release 51.0.1. The source lock is not a verified binary SBOM or a determination of the linked OpenSSL library version. Need actual native/bundled component inventory and advisories/licenses before execution. securesystemslib also contains `_vendor/test-ed25519-upstream.sh`; an executable test script, not a native library. Its crypto extra and optional external KMS providers are separate capability surfaces; no KMS extras were selected.
- The [TUF trusted metadata implementation](https://github.com/theupdateframework/python-tuf/blob/49eb1da48c58cf0cbb0f2e490f7ad39fbd8c1f15/tuf/ngclient/_internal/trusted_metadata_set.py) (blob `4a3362ad95f6998a5a408c83626e6ce41a0853c5`) includes sequential root version, delegated signature, rollback and length/hash checks; this source inspection does not execute them. The id manifest identifies an OIDC identity generation tool; no signing/authentication branch is needed for offline verification. DNS functionality from email-validator/dnspython is an extra risk boundary: [pydantic 2.14.4 networks.py](https://github.com/pydantic/pydantic/blob/1642a816171707dd8c58da6fff8061a59348402c/pydantic/networks.py#L1405) explicitly sets `check_deliverability=False` for its email validation path; the email-validator implementation otherwise permits deliverability queries. That source behavior is not a network-denial proof and must not substitute for process/descendant isolation.

**Production TUF observation** at 2026-12-31T13:32:10.667538Z, from the approved public Sigstore production CDN (no staging or inherited trust cache). Root 16 matched the previously recorded source Git blob and the bytes embedded in the exact candidate Sigstore wheel; request for root 17 returned 404. Timestamp, snapshot and targets versions and expiry were checked and length/hash links checked when declared; two target files matched the declared hashes and the wheel/source bytes. These are structural relationships and exact byte matches only, not a validated signed TUF chain.

| Role metadata | Version | Bytes | Expires UTC | SHA-256 |
| --- | ---: | ---: | --- | --- |
| `16.root.json` | 16 | 5630 | 2027-04-22T19:27:31Z | `27aea7e372aa7864065174f0661784fcf8b0e28b1dbfebeada31a0f1fb19167f` |
| `timestamp.json` | 876 | 449 | 2027-01-06T19:20:04Z | `b47bba878a83e168fe4241df10bea323da007870451cd59aec179adb0635e3b1` |
| `166.snapshot.json` | 166 | 1760 | 2036-10-04T08:51:19Z | `6d61405faa993ba3d07556b79d1e319627cdc06ff879a7b5700967dc25d1d224` |
| `14.targets.json` | 14 | 4942 | 2036-05-09T09:00:52Z | `6a697f7f8908c8ab26c11786ecb490b54acec97fa8c802e399f065f8a0cc1acd` |

| Target | Bytes | SHA-256 | Embedded/source Git blob |
| --- | ---: | --- | --- |
| `trusted_root.json` | 6787 | `6494e21ea73fa7ee769f85f57d5a3e6a08725eae1e38c755fc3517c9e6bc0b66` | `effb0a19e6a0b3f69b3f0a2c72b5c2a02a0ddeea` |
| `signing_config.v0.2.json` | 1034 | `9711a6d5375706957a4859af31c5866a4474f81f0544f9f4b76c9c4f4c8a539c` | `beaadec8d8e704f29aea5a63c885e57c67802906` |

Root and targets advertised thresholds of 3 of 5; timestamp and snapshot threshold 1. All metadata was unexpired at the observation time. No signature threshold, certificate, transparency, authenticated rotation, trust-root freshness after the observation, or independently trusted root bootstrap was established. The exact root and trust-target hashes are corroborated by the source, wheel and CDN comparison, which alone cannot establish trust. The TUF timestamp expires 2027-01-06T19:20:04Z; a later cryptographic run must use fresh authenticated metadata or fail. No raw wheel or raw provenance/TUF payload was retained as a downloadable artifact by these runs; public data can be reacquired by exact identities/hashes where available. The final proposed integration tree again excludes the temporary executable workflow, collector and input files.

Remaining work before a verifier can be executed: independent closure/tool bootstrap review, exact alternative origin evidence (including unresolved source tags), source and wheel capability/attribution review with native/vendor dependency and current advisory evidence, independent production trust anchor and authenticated TUF refresh plan, explicit expected publisher/workflow/source-commit policy, and process/descendant isolation proof. Zero cryptographic verifications so far. A separate bounded execution authorization is still required; no target graph, product or release approval follows. The T02 resolution gate remains open.


#### Focused verifier review and bootstrap evidence — 2026-12-31

Four additional static runs used the existing workflow ID 475635054, CPython 3.12.3 and the earlier sanitized read-only Linux runner pattern. No candidate package code, verifier, build hook or product code was executed. Each reacquisition was limited to a new check on the previously pinned bytes; no target graph changed.

| Run (job) | Investigation revision | Result |
| --- | --- | --- |
| [5 (164048072916)](https://github.com/ottnorml/patrickwerz_wiso-steuer-web-mcp/actions/runs/52983467975/job/164048072916) | `d85ae78eb4c08cb75db51f580e6b4539da7a23f4` | 29 wheel AST/notice/ELF reviews, targeted source comparisons, production root repository cross-check and OSV batch |
| [6 (164049649120)](https://github.com/ottnorml/patrickwerz_wiso-steuer-web-mcp/actions/runs/52983940096/job/164049649120) | `e4598a44280d6fcbc2c0969640e582b655393798` | 15 remaining source comparisons, embedded SBOMs and root history |
| [7 (164051157417)](https://github.com/ottnorml/patrickwerz_wiso-steuer-web-mcp/actions/runs/52984395223/job/164051157417) | `f491681eec557a6902159522ecdbf6b852e5e97c` | two generated version files, RFC3161 SBOM discovery, 190 Rust registry candidate advisory queries |
| [8 (164051988486)](https://github.com/ottnorml/patrickwerz_wiso-steuer-web-mcp/actions/runs/52984640341/job/164051988486) | `9ec58e55d280f673266262cfcf3fd48338b4fd77` | RFC3161 embedded SBOM reconciliation |

Run input digests (respectively): `bcdae9a2a3a1d774eeb50b079fbf43f8acde85858de51e186b3eceae17f549d6`, `1f443e857336f613e3bd49c1e8a35f7d1b7624c093ce15de4aad9bfb0ce80a5e`, `0c09e12b2e496ca9a76aac0a180d730d9732f8f1604f810c3dd06c799a365552`, `100d023d10bd1bcc3890a7ab537772caa52145d0bd4990a9d325353c952a3760`.

Source comparison of non-native package members (excludes distribution metadata and native binaries; ZIPs read in memory, source symlinks skipped without dereferencing): 1,224/1,226 exact matches across 29 distributions, no differing or ambiguous members, 27 complete within this scope. The two missing files are build-generated version modules: urllib3 `_version.py` and platformdirs `version.py`. Their exact build manifests configure those paths; static AST checks of the wheel modules found the expected version literals, zero call nodes and only future imports (SHA-256 `829453f1811d3b6bad72f7c3aaeaf64f2fb1a79af66bd54e53574b34a21d9696` and `b609d6e572335aeb3a734f59a1ae30fb1753f76fb4723ed9b96aeec6b3974a8e`). This is not a reproduced build. The corrected sigstore-rekor-types source repository is sigstore/sigstore-rekor-types; its 14 compared members match. Source tag/commit and byte comparisons establish useful correspondence, not publisher authentication or native build provenance.

| Distribution | Source revision | Matched members | Source ZIP SHA-256 |
| --- | --- | ---: | --- |
| annotated-types | [`542f06d36e28f7192eae1cf74340afe638924130`](https://github.com/annotated-types/annotated-types/tree/542f06d36e28f7192eae1cf74340afe638924130) | 3/3 | `4a1ce93e153ff8e14fbc50bf6f90b2f7687a737696f96d42f12b8bc9a595beb7` |
| cffi | [`fd33e7700f0ebafe6f30bd5053f13327221b77a2`](https://github.com/python-cffi/cffi/tree/fd33e7700f0ebafe6f30bd5053f13327221b77a2) | 24/24 | `4fec9c3c187e8edb50d4c83c7796df456de031a7232dc22255d509eeb61983fa` |
| cryptography | [`0221b028c126b682abadbc37f56f6ca2a2a453f3`](https://github.com/pyca/cryptography/tree/0221b028c126b682abadbc37f56f6ca2a2a453f3) | 112/112 | `17f56b7ea0515f8b48060f9bfbd883421faa827291c315fb175faf9867d82033` |
| dnspython | [`854bedd6d641cb42785d26ca674ed2c0f20131e0`](https://github.com/rthalley/dnspython/tree/854bedd6d641cb42785d26ca674ed2c0f20131e0) | 162/162 | `fdcabca99246f51968059046d78159d881dc87f75cdf39087cca0a6c36e948bb` |
| email-validator | [`97a88cb6474c05cf29f1f9e5e7033e67063a2358`](https://github.com/JoshData/python-email-validator/tree/97a88cb6474c05cf29f1f9e5e7033e67063a2358) | 10/10 | `9511a8fdf6dc3db6a80830682f118d3751ea480d119936853c60069eb146a0ba` |
| id | [`4b37edb7db3b29aa2d147205a9466912ffd0c9b7`](https://github.com/di/id/tree/4b37edb7db3b29aa2d147205a9466912ffd0c9b7) | 5/5 | `26017d8740b023575eb9b5fb71d026301e6e30f9e8e99830dffd5d5c8d0d4aba` |
| idna | [`cb49ceaf1293768c75fb9489befcafaaa327d89a`](https://github.com/kjd/idna/tree/cb49ceaf1293768c75fb9489befcafaaa327d89a) | 11/11 | `a653752517cd121a87e239d6c88b8a1d17300503d9e98390b5a9816663ddd73c` |
| markdown-it-py | [`08b742a244a729969f627d749039567b9f5789ed`](https://github.com/executablebooks/markdown-it-py/tree/08b742a244a729969f627d749039567b9f5789ed) | 68/68 | `352a30ee75dab4e100fc750a11d860c467def118187bca6894a38005e27b4562` |
| mdurl | [`596bf1c8752de45fa576a52c315d6d8cc5bb1a4e`](https://github.com/executablebooks/mdurl/tree/596bf1c8752de45fa576a52c315d6d8cc5bb1a4e) | 7/7 | `1134c84df9e6ee827c61475894566e017296866d1b456beae8475c8b5cade237` |
| packaging | [`19a13d0652ab358ac6be3f069a7fb2f1b304ac73`](https://github.com/pypa/packaging/tree/19a13d0652ab358ac6be3f069a7fb2f1b304ac73) | 23/23 | `b70a9c8aa5005b45baceb1f18a314f12890a483e14e789c41d2a7f9942ef7c4f` |
| platformdirs | [`47422a946bd8ac67c1bd3a63794dcbecf594b92a`](https://github.com/tox-dev/platformdirs/tree/47422a946bd8ac67c1bd3a63794dcbecf594b92a) | 15/16 | `a898ec044fb9d5b8e26064700014a4857d1a0683e84a366f7369f46aff6222ef` |
| pycparser | [`3ec766b7cd94724cba714296509604597ea4ce4e`](https://github.com/eliben/pycparser/tree/3ec766b7cd94724cba714296509604597ea4ce4e) | 8/8 | `872df5dd94418591ea0f2f1739444a73c2a1d98aad759df00f32a32fc59196fc` |
| pydantic | [`1642a816171707dd8c58da6fff8061a59348402c`](https://github.com/pydantic/pydantic/tree/1642a816171707dd8c58da6fff8061a59348402c) | 108/108 | `a77b853c5ed76a73ee803d1d3762203ef98d950340d0b7b0884d722baddd280e` |
| pydantic-core | [`1642a816171707dd8c58da6fff8061a59348402c`](https://github.com/pydantic/pydantic/tree/1642a816171707dd8c58da6fff8061a59348402c) | 5/5 | `a77b853c5ed76a73ee803d1d3762203ef98d950340d0b7b0884d722baddd280e` |
| pygments | [`64507438bea2cfa7407900a05c14b18310549f2e`](https://github.com/pygments/pygments/tree/64507438bea2cfa7407900a05c14b18310549f2e) | 343/343 | `be27bdbe89fabdbd77859fe34a0ec8d3d57c24d468b05145bb309bf3a59c678e` |
| pyjwt | [`7d5ef55e42ce42221f58dc49943e92ccad1fa66a`](https://github.com/jpadilla/pyjwt/tree/7d5ef55e42ce42221f58dc49943e92ccad1fa66a) | 13/13 | `3d8d6bb68ae5d38d875ab32215863417e8e8aa7087e7821ae572b3fdaa6ed78e` |
| pypi-attestations | [`7951517b72588dd75973cf33d526bb0c620a81bd`](https://github.com/pypi/pypi-attestations/tree/7951517b72588dd75973cf33d526bb0c620a81bd) | 5/5 | `d95791484651d6b14627a5621bd4131ad993444c5f62c78726bd69daead97306` |
| rfc3161-client | [`0b64b07260532624957e1dce2186a128c97de8aa`](https://github.com/trailofbits/rfc3161-client/tree/0b64b07260532624957e1dce2186a128c97de8aa) | 8/8 | `f74a92ddeefd09f71e6351b35f9b368cb0764cb8b0bf3842190d07cf5e072fa2` |
| rfc3986 | [`7a64092490c1b3c4f354b9b14d060fa758d66848`](https://github.com/python-hyper/rfc3986/tree/7a64092490c1b3c4f354b9b14d060fa758d66848) | 13/13 | `85262e9e8c1a1f9ab0c71127a896d50d2155ce3c40ad746b2990b963cbed1e58` |
| rfc8785 | [`4d9b161f6054301d98d0566e813d020fb019ee10`](https://github.com/trailofbits/rfc8785.py/tree/4d9b161f6054301d98d0566e813d020fb019ee10) | 3/3 | `7337b807d0a354589cdab84d9d3c360e1019729ed45101c98d10ec3536d2e65d` |
| rich | [`6ac483cbea39cab124dfd3483bba70ffafb71050`](https://github.com/Textualize/rich/tree/6ac483cbea39cab124dfd3483bba70ffafb71050) | 101/101 | `acbc7ee9b9de8eaab982f04cf25f7fa29c31d45c64e359eca5a4ebf32c71db39` |
| securesystemslib | [`040b9a93d50ebfb20aa2780035b9081950e06114`](https://github.com/secure-systems-lab/securesystemslib/tree/040b9a93d50ebfb20aa2780035b9081950e06114) | 45/45 | `ed495c4bdefacb284a953aa8f274d2e86532132ad0e0459f7c9827e7f481e258` |
| sigstore | [`c2e3f93e0cbc27afdc2a52ed002e16a164c03c48`](https://github.com/sigstore/sigstore-python/tree/c2e3f93e0cbc27afdc2a52ed002e16a164c03c48) | 37/37 | `18188f25f553d40a41a19c1fc6194defea089cd33c379315f88814e61d0a9f50` |
| sigstore-models | [`37298a877cea18c487e7bb8dcee067b759a87b6c`](https://github.com/astral-sh/sigstore-models/tree/37298a877cea18c487e7bb8dcee067b759a87b6c) | 17/17 | `867608f0b498b96e21296934860897892188c4a136abe253a14d752533c11254` |
| sigstore-rekor-types | [`da0fb863dd8dca56f2c114f6fdc1df80230c1954`](https://github.com/sigstore/sigstore-rekor-types/tree/da0fb863dd8dca56f2c114f6fdc1df80230c1954) | 14/14 | `325cf0a195f8fe7ca8c116eb8144ee608622065f7f49a8f27527558b67a561a2` |
| tuf | [`49eb1da48c58cf0cbb0f2e490f7ad39fbd8c1f15`](https://github.com/theupdateframework/python-tuf/tree/49eb1da48c58cf0cbb0f2e490f7ad39fbd8c1f15) | 21/21 | `3fd3a2e707b2f256aca9a1f5bc7cd9ada924df32d23cffa19f802ef387e11190` |
| typing-extensions | [`f29cd28d8ed7642cafb1d18daf5aa41be6a5c0aa`](https://github.com/python/typing_extensions/tree/f29cd28d8ed7642cafb1d18daf5aa41be6a5c0aa) | 1/1 | `79932990403cf6813c6134e6718c11fb86efc8c3cdefbeb108e9d61a1ff0917d` |
| typing-inspection | [`ac51ff60a324975c2217a977362f99f28e2d9993`](https://github.com/pydantic/typing-inspection/tree/ac51ff60a324975c2217a977362f99f28e2d9993) | 5/5 | `115f76457c9db55f80a5fd6db66b21b48f62fa7dec0c2fb9e877d38039fa3612` |
| urllib3 | [`2cb4be9effbdb919d95b20b7142d71826f5d103b`](https://github.com/urllib3/urllib3/tree/2cb4be9effbdb919d95b20b7142d71826f5d103b) | 37/38 | `3246e4708826f0df62d0763a5f0c98c93205d1fc7e8875c8606a2ba07bdea6f7` |

AST scan parsed 1,143 Python members without parse errors. Network, process, dynamic import and credential/environment call candidates were recorded; heuristic classifications include false positives (e.g. built-in id and non-network uses of ssl/urllib). This is not reachability analysis. Sigstore OIDC/signing, TUF fetchers, id ambient credentials/processes, securesystemslib GPG/KMS, DNS, plugin loading and CFFI/native code remain relevant capability boundaries. License text candidates (40 paths, including source false positives) and source matches are recorded in the runs. All nine previously unavailable provenance identities have now been compared on non-native package members; two of these contain native binaries (cffi, pydantic-core), which remain outside source correspondence. rfc3986's abbreviated Apache notice and RFC3161's tsp-asn1 workspace component (no separate license field in SBOM or Cargo manifest, top-level Apache-2.0 text) require obligation review; missing fields do not establish noncompliance. No blanket license clearance.

**Native and advisory findings.** Four ELF64 dynamic tables were parsed without loading libraries. No RPATH/RUNPATH or dynamic libssl/libcrypto/libffi entry was found. This does not rule out static linkage, dynamic loading or hidden dependencies. The cryptography wheel contains CycloneDX SBOMs `4dacfffde867539e38f842d173ba0c2a23cbd31dd38d9c5b05fe2841f25eb37f` (40 Rust components, matching 41 source-lock entries except root) and `ab945da31f1bf46a8207c8293b1d7f088759228ba482bfc5ce36ca72dd56e552` (OpenSSL 4.1.1, corroborated by binary string). Pydantic-core SBOM `5561ce3d6e8d2e07d202908fb0f713bc7e18dc2c141a14560bda955e01098850` lists 101 Rust components, matching 102 source-lock entries except root. RFC3161-client SBOM `4ca6c343717dac10c513020a276e258096cb4e75dddc96ec3900622c830eec4c` lists 45 of 77 source-lock identities; 32 lock-only (including root); no SBOM-only entries. Its source config enables vendored OpenSSL and Cargo.lock includes openssl-src 300.6.0+3.6.2; actual linked version remains unconfirmed. CFFI libffi version remains unresolved. SBOMs are publisher-provided declarations, not authenticated build attestations.

OSV on 29 verifier PyPI identities returned zero affected identities (response SHA-256 `64f1c6b2af1f550b97719da740700287dfd5c632d62b38a32f68c0bd65971062`). A separate OSV batch on 190 distinct public registry identities from the three Rust source locks returned five affected name/version pairs (response SHA-256 `8c82234f7ce9007d5ee3e92edd3a3794be7f808c9c555911d49dd93063e25b73`):

| Candidate | Source lock | Advisory identifiers |
| --- | --- | --- |
| anyhow 1.0.102 | rfc3161-client | RUSTSEC-2026-0190 |
| block-buffer 0.12.0 | rfc3161-client | GHSA-qwgh-2vcv-g2f7 |
| serde_json 1.0.149 | rfc3161-client | RUSTSEC-2026-0649, RUSTSEC-2026-0650, RUSTSEC-2026-0659 |
| serde_json 1.0.151 | pydantic-core | RUSTSEC-2026-0649, RUSTSEC-2026-0650, RUSTSEC-2026-0659 |
| url 2.5.8 | pydantic-core | RUSTSEC-2026-0592 |

Pydantic-core's two affected pairs are present in its embedded SBOM; RFC3161's block-buffer is present, whereas anyhow and serde_json 1.0.149 are lock-only. Absence from the SBOM is not proof of absence from the binary. Actual affected-path applicability, upstream mitigations, OpenSSL and libffi advisories and attribution remain open. No execution clearance follows from the green collection jobs.

**Independent bootstrap candidate.** The immutable [root-signing repository revision](https://github.com/sigstore/root-signing/tree/c2f8b701c96d69c30d2da77bf82d361075df1f2d) matches the observed root v16 and both trust target hashes. [Sigstore's bootstrap instructions](https://github.com/sigstore/docs/blob/f889f034e4b70f558ab15c171a04e684583fb2e9/content/en/cosign/system_config/installation.md#L150) describe starting at root v10 because of a backward-incompatible change, and manual verification from the original public ceremony. An independent downstream project [Shipyard](https://github.com/submariner-io/shipyard/blob/c7d87a5c1df0c5a443d88daf51d91aa4858464da/package/Dockerfile.shipyard-dapper-base#L103) pins root v10 SHA-256 `836bff947925edfc23eb9ce17af66fb1e43bb5e2bdd240520985ae52b585eae9`; the fetched historical root matches this published pin. The full root history 1–16 was acquired, with sequential version and signature key-ID presence checks against previous and new root roles (threshold 3 of 5; ECDSA P-256). No signature or key authenticity verification occurred. Historical expired roots are not acceptable final roots.

| Root version | SHA-256 | Previous-role signature IDs present |
| ---: | --- | ---: |
| 1 | `cd7549b15e7b4e660a89c950bca1bce262a524a5cf909952b66951b5c8667bc6` | — |
| 2 | `f5ad897c9414cca99629f400ac3585e41bd8ebb44c5af07fb08dd636a9eced9c` | 5 |
| 3 | `f612679ba5a4d31421e65068faa035ea363257edcaf22a555b9c49d189a2d4ef` | 3 |
| 4 | `db9f88395e55e837c6926a5774f1031fd37faccdae828cc0e39304b63bb0378f` | 4 |
| 5 | `e2a930b2d1d4053dd56e8faf66fd113658545d522e35d222ccf58fea87ccccf4` | 4 |
| 6 | `62ec47d19857cb6cecf385ad72290c21f7600eea11b98576ea69dcadb1affea5` | 5 |
| 7 | `c86f493b010dc9656004c86029570b2cf9b1f9ce2c57e2e0ce91fbb008067570` | 4 |
| 8 | `1c86543d6777efe42d609b4e45f9fa1904c1c412bb5e2d3b64128e8b042fc641` | 4 |
| 9 | `d9a9799ffe80d937ef4a641e2111a71163712ca6298224dee7d60f57021cd403` | 5 |
| 10 | `836bff947925edfc23eb9ce17af66fb1e43bb5e2bdd240520985ae52b585eae9` | 5 |
| 11 | `641adcaddce7b4af7d7ce81d8b58fa5dc871f13af48097dbf543597677702587` | 5 |
| 12 | `5fe1e509a47277183a004745942c0a116379297da9f1cca529774320f1a5dfab` | 5 |
| 13 | `39277f1fbd482f84d924b6cb77748f62ab0f031b3b5b9b29e681dae056c32250` | 5 |
| 14 | `c8c41ec13f06ccabf5b48541ee2550098b4c7b5349e1d180390c29a7d5c2642c` | 5 |
| 15 | `73747011d0857ada15479a16c4cae0f3ed03aac698b523b97e1de314ac9d9ca8` | 5 |
| 16 | `27aea7e372aa7864065174f0661784fcf8b0e28b1dbfebeada31a0f1fb19167f` | 5 |

The independent downstream hash is corroboration, not an operator-approved trust anchor or proof of the original ceremony. A future approved verification must establish trust in the initial pin independently, verify both old/new signature thresholds and canonical serialization for sequential root rotation, enforce final expiry/rollback and timestamp/snapshot/targets signature/hash links, then freeze authenticated trust bytes for isolated offline use. Do not use the unreviewed candidate's own embedded root as its sole bootstrap. No TUF or provenance signatures have been validated.

The requested deeper static review has produced useful evidence and new blockers, but the recursive verifier investigation should be reassessed for proportionality before further expansion. No change to the accepted governance or D01/D08 requirements, no waiver, and no new gate closure is implied. The temporary workflow and inputs are removed from the proposed integration tree. Full raw payloads are not retained; exact run revisions, digests and structured summaries above are the durable evidence. Product and verifier execution remain subject to the existing approvals.

#### Bounded Linux engineering candidate delta — 2026-12-31

After the approved stage-specific D01/D08 amendment and integration of the defect plan, reuse the existing macOS target resolution and static artifact evidence instead of recursively expanding the optional verifier. Integration base `c5bed5e1c81cfb9e90f381c8c6793887b1b1f7d7`; historical `pyproject.toml` blob unchanged (`1f256b6b7bef638dd9525de1e7f72f1c68dbf486`). The 82 distinct recorded name/version pairs include 67 platform-independent wheel files and 15 macOS-specific wheel files. Review of the retained wheel-METADATA projection (inventory SHA-256 `8228db6035a9c02ee187acb15c48c409f2dc191e9ae1727026669b89e767d4e3`) used pre-existing local packaging 25.0 to check every active PEP 508 edge, extra, selected version constraint and Requires-Python against the existing fixed pins. With explicit marker environments for macOS ARM64 CPython 3.14.11 and Linux x86_64 CPython 3.12.3, the same exact identities satisfy the four input graphs (38 baseline runtime, 40 candidate runtime, 6 build, 80 engineering; 82 union). Active dependency-edge counts differ (58/59/5/104 vs 62/63/5/109); active extras are pyjwt[crypto] and, in engineering, cachecontrol[filecache]. This is a local metadata consistency check, not a Linux resolution, lock, installed graph or validation of as-yet-unseen Linux wheel METADATA.

[Spike evidence, run 53005700105, job 164122723815](https://github.com/ottnorml/patrickwerz_wiso-steuer-web-mcp/actions/runs/53005700105/job/164122723815), exact [revision `0bcc685dd9ef4bb7ba292a13d43cb94980edeb25`](https://github.com/ottnorml/patrickwerz_wiso-steuer-web-mcp/commit/0bcc685dd9ef4bb7ba292a13d43cb94980edeb25), succeeded at 2026-12-31T17:09:35.404557+00:00. It used the same stable workflow path/name, pinned checkout, read-only permissions and sanitized synthetic home as previous collection runs, Ubuntu 24.04 x86_64, glibc 2.39, system CPython 3.12.3 (interpreter SHA-256 `e50d468e8b0adfb05733f5b87b3cff34829c4a8c1aea50c865aa8bdfe4bb150f`) and the pre-existing OS packaging 24.0 parser (module digests in log). Command: `/usr/bin/python3 -I -S .github/spikes/t03-linux.py`. Only the 15 exact already inventoried public PyPI release JSON listings were fetched using HTTPS, no proxies/redirects, bounded duplicate-free JSON; no new wheel bytes, install, import of candidate packages, resolver/build hook, browser, WISO request or private data. Positive universal-tag and negative foreign-tag checks passed. For each fixed identity a non-yanked compatible listed wheel was identified using actual runner-supported tags and Requires-Python. Prefer the three exact earlier inspected Linux files where available, otherwise the best supported tag (deterministic filename tie-break). All 15 release Requires-Dist JSON digests match the retained release metadata. All 15 release vulnerability arrays were empty at observation time; not a new complete pip-audit/native/vendor audit.

| Linux candidate wheel (published listing only) | SHA-256 | Bytes | Existing static byte evidence |
| --- | --- | ---: | --- |
| `ast_serialize-0.13.1-cp39-abi3-manylinux_2_17_x86_64.manylinux2014_x86_64.whl` | `9f99786e0d62082a5b121b3437f3167562133711df22128de1e9886f57f0b226` | 1313260 | Not acquired |
| `cffi-2.1.1-cp312-cp312-manylinux2014_x86_64.manylinux_2_17_x86_64.whl` | `c1453022f490d2459a11819d83ad1d586e9ff65a12ac3e705ffebd46d3685dcf` | 221822 | Prior verifier collection; no execution |
| `charset_normalizer-3.5.3-cp312-cp312-manylinux1_x86_64.manylinux_2_28_x86_64.manylinux_2_5_x86_64.whl` | `e5e4785d8a0adeadfbdf75f4efc357911842674651cbafd7e97f69b11ec3cbc6` | 257134 | Not acquired |
| `coverage-7.18.1-cp312-cp312-manylinux1_x86_64.manylinux_2_28_x86_64.manylinux_2_5_x86_64.whl` | `a7932ac79214a137152d1512cf39c428d84be0c9310bbef7a1f9e52a4a05d049` | 267487 | Not acquired |
| `cryptography-51.0.1-cp311-abi3-manylinux_2_34_x86_64.whl` | `17805e0fa1d90997b0841d4091e7f96b333af9ad5807f6dfee3ea2e630f5ed54` | 4922676 | Prior verifier collection; no execution |
| `greenlet-3.5.6-cp312-cp312-manylinux_2_24_x86_64.manylinux_2_28_x86_64.whl` | `975736b002ed080d124cf81a79cb7e05cb26d6b3f5c7a7b651c0fcce70353aa1` | 621404 | Not acquired |
| `librt-0.17.0-cp312-cp312-manylinux2014_x86_64.manylinux_2_17_x86_64.manylinux_2_28_x86_64.whl` | `afa8a6a1916f155e6f35c48d6cb547849af79e07060e36b6aaec1d1c63dc3c7e` | 623563 | Not acquired |
| `markupsafe-3.0.4-cp312-cp312-manylinux2014_x86_64.manylinux_2_17_x86_64.manylinux_2_28_x86_64.whl` | `8e124f974786f831d6043728e38296969d3579db8896fe004682f5758e613581` | 22985 | Not acquired |
| `msgpack-1.2.4-cp312-cp312-manylinux2014_x86_64.manylinux_2_17_x86_64.manylinux_2_28_x86_64.whl` | `c4d5bbdbea8f5669b3a734d6c226772804fb120848f99cbe63a0ddee63b049c9` | 475652 | Not acquired |
| `mypy-2.5.0-cp312-cp312-manylinux2014_x86_64.manylinux_2_17_x86_64.manylinux_2_28_x86_64.whl` | `6fdf0e5acf0a639c394e3bed30cf3993ad9fe005f4a054038f338ec7f24e6754` | 15423171 | Not acquired |
| `playwright-1.66.1-py3-none-manylinux1_x86_64.whl` | `e7914239af3b60589b8f6c19ee6fb04a9d65ee094d1be30e7e839f5e71440aa7` | 54767847 | Not acquired |
| `pydantic_core-2.50.5-cp312-cp312-manylinux2014_x86_64.manylinux_2_17_x86_64.whl` | `470bbc2495367f60d3ca849a8039e4c164701d10637e7743f4427d92651bdb6d` | 2264846 | Prior verifier collection; no execution |
| `rpds_py-2026.12.2-cp312-cp312-manylinux2014_x86_64.manylinux_2_17_x86_64.whl` | `766949b55603920e450a9f38025af80cedd35d0af0237162067d929efa82aa9f` | 370768 | Not acquired |
| `ruff-0.17.8-py3-none-manylinux2014_x86_64.manylinux_2_17_x86_64.whl` | `c7bd5ecaa7d7546b337e0219be60a935b1bb9ef390fa337c7879b691bc022824` | 10681754 | Not acquired |
| `tomli-2.5.0-cp312-cp312-manylinux2014_x86_64.manylinux_2_17_x86_64.manylinux_2_28_x86_64.whl` | `6cf74416bdc94ae458b14e37286c1073081850ac8459a00d0c5efef5d44294c6` | 286435 | Not acquired |

Thus 70/82 candidate files have existing static byte-level receipts (67 unchanged universal files plus the three exact Linux receipts); only 12 new files (85111460 bytes) need bounded static acquisition and reconciliation, not a repeated review of the entire graph. This is coverage of candidate file integrity checks, not adoption clearance or retained wheel bytes. The exact filenames and hashes above bound any proposed new acquisition; obtain explicit authorization before downloading them. Check the actual Linux wheel METADATA/RECORD, notice and startup paths and bundled native identities against the reviewed graph; reconcile any differences rather than silently changing pins. The existing pydantic-core Linux SBOM findings (serde_json and url advisories) are relevant to the product candidate, not merely the optional verifier. Triage those exact applicable findings, cryptography/OpenSSL and CFFI/libffi evidence, scoped Playwright driver/browser evidence and the remaining license/notice issues. Do not equate release JSON vulnerability arrays with completed SCA. The optional verifier and its exclusive dependencies are not selected for execution; do not extend their audit without concrete need.

Next establish the reviewed Linux provisioning/build inputs and process/descendant network/filesystem isolation with no real state, separate acquisition from execution, and obtain explicit scoped execution approval. Do not run newly acquired packages or build hooks, change the product manifest, install a browser, create a purported lock or claim compatibility based on this listing comparison. The target macOS installed-artifact evidence, required engineering tools/scanners, actual locked build/constraints and applicable foundation checks remain open. No target execution, live access or release authorized; T02 remains open. Remove the temporary collector and workflow from the proposed integration tree.


#### Authorized Linux wheel delta and isolation findings — 2026-12-31

The owner separately approved acquisition and risk-based static review of the twelve exact file identities in the preceding table, reuse of prior receipts, relevant advisory/license review and synthetic CI isolation probes. No package execution, new candidate identity, browser download, verifier adoption or live access was authorized. Use integration `c5bed5e1c81cfb9e90f381c8c6793887b1b1f7d7` and the same stable `Spike evidence` workflow identity.

| Run / exact revision | Observed outcome |
| --- | --- |
| [53007825386](https://github.com/ottnorml/patrickwerz_wiso-steuer-web-mcp/actions/runs/53007825386), [`66dbbadd7763c7df1b53db88c1417481916d1667`](https://github.com/ottnorml/patrickwerz_wiso-steuer-web-mcp/commit/66dbbadd7763c7df1b53db88c1417481916d1667) | Static job 164129853578 completed eight exact receipts, then stopped at Playwright's internal/filename tag disagreement. The independent isolation job 164129853135 failed before any candidate execution. |
| [53008145470](https://github.com/ottnorml/patrickwerz_wiso-steuer-web-mcp/actions/runs/53008145470), [`73f6e374e9ccb3ae5c4bc07b021ddbeb8303b24e`](https://github.com/ottnorml/patrickwerz_wiso-steuer-web-mcp/commit/73f6e374e9ccb3ae5c4bc07b021ddbeb8303b24e) | Collector defect: embedded JSON boolean used as a Python literal; failed at startup, no downloads. |
| [53008274829](https://github.com/ottnorml/patrickwerz_wiso-steuer-web-mcp/actions/runs/53008274829), [`dd6ba3f769d4fbf422e6e3f1ea11960edfd57af8`](https://github.com/ottnorml/patrickwerz_wiso-steuer-web-mcp/commit/dd6ba3f769d4fbf422e6e3f1ea11960edfd57af8) | Job 164131370746 completed the four remaining receipts and bounded OSV queries after correcting JSON decoding. Explicitly report tag disagreement rather than mislabeling the compatibility check as passed. The previous eight complete receipts were not fetched again; Playwright was reacquired for the new diagnostic. |

All jobs used the pinned checkout action, read-only permissions, sanitized synthetic home, system CPython 3.12.3 x86_64/glibc 2.39 and the pre-existing OS packaging parser, not candidate code. System interpreter SHA-256 `e50d468e8b0adfb05733f5b87b3cff34829c4a8c1aea50c865aa8bdfe4bb150f`. Bounded HTTPS public PyPI exact release and artifact retrieval, no redirect/proxy, duplicate-key rejection; verified exact listing/name/version/length/SHA-256 and safe ZIP paths/full RECORD coverage in memory. Positive and negative archive fixtures passed. No installs, extraction of candidate archives, candidate imports, build hooks, browser launch or private data. Independent receipt comparison reconciled all twelve approved identities, 85111460 unique bytes, 1977 hashed RECORD rows, 24 notice candidates and 271 native/executable candidates (234 in mypy). All twelve actual normalized wheel Requires-Dist sets match the exact release metadata and the retained macOS wheel metadata; Requires-Python accepts the chosen interpreter. This corroborates the fixed graph candidate, not an actual locked resolution/install. No new package versions. The runner inputs are transient, not a retained wheelhouse.

| Package | RECORD rows | Notice / native candidates | METADATA SHA-256 | Provenance document SHA-256 or absent |
| --- | ---: | --- | --- | --- |
| ast-serialize | 9 | 2 / 1 | `f6005532f49c7c552572bfab83625c00b7d6fb886067d416da0601c28111acf7` | `be23e80f76c839e131f696473e72e5638d83e39c5caec5feadfeb203a293ba05` |
| charset-normalizer | 20 | 1 / 2 | `e2670ffc491022ebfae4daab957be0b54fdde29dabbdfea1e104c58d664f98e3` | `3a5445dd7e80a7d47d65f6543496ca122442923c92085bdc6f18be1c9b2c3987` |
| coverage | 61 | 2 / 1 | `bd6c50e7099a64c0dae6544d623f9614e7cdb3a192bff649bdf7f25542c550f6` | `67cb78c20ba1bbe78631715ee440d4401851a9742b11ed1f925859705a06d154` |
| greenlet | 98 | 2 / 3 | `b9b4cbbc1f3165e50fbc4696c433fe82b8a151fde65eede28fb6ec5efb3e1fab` | HTTP 404 |
| librt | 20 | 1 / 7 | `b4b1746db150f34ffdc85a88b43e6dc64e5cc77189e4c8cbffbeecb73a36ad77` | `51478cdc6469db36a7b9ebbac4f77388399b32daca5fb927b7173584a78e5f9f` |
| markupsafe | 10 | 1 / 1 | `66767d76388ece15d49d50dafb655891ef5d868715e7128e7f7d737a70b353c4` | `cb4ad7e8cf0d4d29d75954b8d7a4060e7b8858e0e1a262d4f17ef8531d10d161` |
| msgpack | 9 | 1 / 1 | `40c51f2c740b8ff4707b6745cb872cf1bb9a577032ffe30969761038a4e5e563` | `cc599524c9fdf802ab4b33d26261da186ebd7374bd330840953c948f7e286a23` |
| mypy | 1481 | 3 / 234 | `24652afe3528ff81018a8d9abff67d83487a7a39a69e0c62e88ff90b97835903` | HTTP 404 |
| playwright | 239 | 8 / 14 | `98f856db0e64068e65b926197cc2c57e80add61cf74e2dd1b1f0950b19ed854a` | `e3d0768382eb6f313c39963508f3f74637f985fa20958c7d0f5e0753518fe088` |
| rpds-py | 8 | 1 / 1 | `29ef46dfadedf8778ac2ac9fb52f8034d37d42496be438d737e29dd6d82d18d0` | `2c509a035d36af4ed2f7a08610f7b302d21cce62cdbad38b787f4f9eded30071` |
| ruff | 8 | 1 / 1 | `59311f8665d2121e807d36d0fe38f6e81fd9006941d2a6caf519ddb266b53f44` | HTTP 404 |
| tomli | 14 | 1 / 5 | `0d7d3b46cb99dac60216978cebca446f9ec3a21fd3e1f9650086a2e373654e27` | `a3911c6cb9962f7ed38ca2d55fa414d673d87a3878e50a973ee30d040231a47e` |

**Outcome:** 82/82 proposed Linux candidate files now have static byte-integrity receipts across the investigations (67 universal, three earlier Linux variants, twelve new). Nine new provenance documents retrieved, three exact-file HTTP 404 responses; zero cryptographically verified. Credible origin corroboration for the three without documents: official release tags [greenlet 3.5.6](https://github.com/python-greenlet/greenlet/tree/abfe740315a9926ff180c622cf02f122c07f9126), [mypy v2.5.0](https://github.com/python/mypy/tree/f3fedbcd65d9552b0027ef959ee1633d8b5624c7), [Ruff 0.17.8](https://github.com/astral-sh/ruff/tree/9c57bfb5156c57d704518ceee4fbbc39545a5ace); the respective source manifests (blobs `2f77ada8b26bf2dbde39ba600636f191d338e2de`, `9a3c8c6256c715acb107c36cff31e9b2e387ae2b`, `c79e8e057e67bb4f794b5199bbb06d3da1dadc89`) confirm the intended build/license shape. This is release/source correspondence, not publisher authentication or source-to-binary proof. Coverage.py's Linux wheel contains the same previously reviewed 205-byte `a1_coverage.pth` SHA-256 `ef2ed06d19867ec669c09a804060666a9cd5e383af0a9d11aa2de79b77d448e8`; no other new startup path was detected. Preserve environment sanitization before Python startup.

**Playwright packaging discrepancy.** Eleven new files have matching compatible internal and filename wheel tags; the exact selected Playwright filename declares `py3-none-manylinux1_x86_64` but its WHEEL member declares `py3-none-any`. The source [setup.py at the previously reviewed release revision](https://github.com/microsoft/playwright-python/blob/fd003768bd6f407ff2a9b9625df072d759031af7/setup.py#L185) (blob `c1d589bf0e33d66499f24fb347f0f8a215f95904`) copies a universal base wheel to the platform-specific filename, adds that target's driver files, and rewrites RECORD, explaining the observed tag discrepancy without proof of a reproduced build. Do not treat this wheel as universal, silently normalize the evidence, or relabel/repack it. Select only the reviewed exact Linux filename/hash, check native architecture before execution, and verify actual installer/driver behavior later under confinement. The driver package declares 1.66.1, browsers.json SHA-256 `d70d76f8d6962534df5511563dc88340e0e88d47482d525e2dbee2430f9a403a` specifies Chromium/headless shell 1260 (161.0.8219.4), FFmpeg 1013. Linux bundled Node binary: 153,670,584 bytes, SHA-256 `6ed25b3b5f44fc7cc4802bd4e71535b0a55a0b693f4d60c7f134b0ee06042a33`; WebP WASM hash matches earlier macOS receipt. Source pins Node 26.15.1; [the Node vendor notice](https://nodejs.org/en/blog/vulnerability/december-2026-json-parse-vulnerability) confirms that version fixes the reported critical JSON parser issue in earlier 26.x versions. This is source-level version comparison, not verified bundled Node version or comprehensive vendor advisory coverage. Browser artifacts, browser advisories and live/browser compatibility remain separate; no browser provisioned.

**Current advisory delta (2026-12-31, 17:27 UTC).** Five OSV batch responses cover 82 public PyPI release identities and 356 distinct public crates.io name/version pairs in total, drawn from the newly observed embedded SBOMs (ast-serialize 96 declared components, rpds-py 17, Ruff 318; exclude local/workspace purls, deduplicate registry pairs) together with the two previously observed pydantic-core affected pairs. The combined query count is 438. Request/response digests:
- 100 identities: `c43a7db136c53a4b3b529891220747754ee4c6e0f13c0068847bb355e552d5fe` / `61b8fb8e96f314060cab5dabe49950fbc495d31b350572ddb37102379322427a`.
- 100 identities: `bd7ae3721afe330cb23f6f6da69f3e9541bcef348860f815fc25307ec2e5221c` / `227ddc9e37f8c0b2b3ccd28a72baf716f498566e0267d205cd2b2218e5352e72`.
- 100 identities: `41383fdb44c120f0e073fb95caecbe381d9d55d23860355f0f43da69be88d3b1` / `496ad7e9264889b3ba5dacd0cb664b50ee13c542c059049665f88ed90bfba60c`.
- 100 identities: `3228a9c1085bad36cfd3f25f476781061fa11af2140767175794f649cb6eb0c2` / `1686356a5746300372e34a76fdbd2e5dba07f73e4c5b6edd4bd1055d5c957a53`.
- 38 identities: `d32e808bff4f075268b113177eb1c3b8b0ad1f78b4b2b283f0825bab80f259d4` / `4c225bea225699956722dd9e2984769b5fa13d4766089f075403b41920f1cb6d`.
Zero affected PyPI release identities; eight registry name/version pairs returned advisories or informational maintenance findings. This is a bounded current OSV query, not pip-audit, exhaustive native inventory, vulnerability reachability proof or complete security clearance.

| Declared component / parent | Finding | Bounded assessment |
| --- | --- | --- |
| anyhow 1.0.100 / ast-serialize | [RUSTSEC-2026-0190](https://rustsec.org/advisories/RUSTSEC-2026-0190) | Specific error-context/mutable-downcast path; engineering-only parser, reachability not established. |
| rand 0.8.5 / ast-serialize | [RUSTSEC-2026-0097](https://rustsec.org/advisories/RUSTSEC-2026-0097), GHSA-cq8v-f236-94qc | Reentrant custom logging/RNG path; engineering-only, feature/use applicability unverified. |
| crossbeam-epoch 0.9.18 / Ruff | [RUSTSEC-2026-0204](https://rustsec.org/advisories/RUSTSEC-2026-0204) | Invalid pointer formatting path; confined dev-only scope proposed, not verified unreachable. |
| rustix 1.1.5 / Ruff | [RUSTSEC-2026-0486](https://rustsec.org/advisories/RUSTSEC-2026-0486) | Zero-length xattr buffer path; restrict tools to reviewed synthetic/tracked files, no host state; reachability unverified. |
| paste 1.0.15 / Ruff | [RUSTSEC-2024-0436](https://rustsec.org/advisories/RUSTSEC-2024-0436.html) | Unmaintained informational advisory, not a demonstrated runtime vulnerability. Track upstream changes; no replacement solely for this notice. |
| serde_json 1.0.151 / pydantic-core; 1.0.154 / Ruff | [0649](https://rustsec.org/advisories/RUSTSEC-2026-0649), [0650](https://rustsec.org/advisories/RUSTSEC-2026-0650), [0659](https://rustsec.org/advisories/RUSTSEC-2026-0659) | Affected deserialization paths involving RawValue, untrusted JSON and boolean map keys; pydantic-core's exact release [JSON validator](https://github.com/pydantic/pydantic/blob/1642a816171707dd8c58da6fff8061a59348402c/pydantic-core/src/validators/json.rs) uses jiter and the inspected [serializer shared code](https://github.com/pydantic/pydantic/blob/1642a816171707dd8c58da6fff8061a59348402c/pydantic-core/src/serializers/shared.rs) uses serde_json serialization APIs. Not exhaustive reachability evidence; no untrusted/live payloads, re-evaluate patched upstream binary before broader use. |
| url 2.5.8 / pydantic-core and Ruff | [RUSTSEC-2026-0592](https://rustsec.org/advisories/RUSTSEC-2026-0592.html) | Nested blob URL origin calculation; inspected exact [validator](https://github.com/pydantic/pydantic/blob/1642a816171707dd8c58da6fff8061a59348402c/pydantic-core/src/validators/url.rs) and [URL implementation](https://github.com/pydantic/pydantic/blob/1642a816171707dd8c58da6fff8061a59348402c/pydantic-core/src/url.rs) use Url but no origin call found there. Not proof of absence from binary or transitive callers; patch is url 2.5.9. |

The three observed new SBOM digests are ast-serialize `333cafefd36e41593b4db01d312ccd1d9d6d13840c89fce98f7b3d1bf385ce9c`, rpds-py `c18b4fe9ed584ef5bfa9e1296fd946ae282c2bc719b5961d7b69fc598174d348`, Ruff `5ff4e89d42e97b75e770e780b38071a5ef7d7d2d921130e0e07a27f86a055c48`. These are publisher declarations, not binary build attestations. No optional verifier-only registry expansion. The existing Linux cryptography wheel's OpenSSL 4.1.1 is affected by the vendor's [December 22 and 29 notices](https://www.openssl-library.org/news/vulnerabilities-4.1/index.html) (CVE-2026-107495, 133887, 72896, 120664, 121481, 95690; vendor low, affected before 4.1.2). Paths concern CCM usage, non-default RSA padding, certificate verification policy, very large input and DTLS. No such input or protocol is required for a bounded offline synthetic build; actual applicability in cryptography/product use is not established. Review updated binary and relevant path coverage before broader execution; no assertion that 4.1.1 is advisory-free. Actual CFFI libffi identity remains unresolved; upstream [v2.1.1](https://github.com/python-cffi/cffi/tree/fd33e7700f0ebafe6f30bd5053f13327221b77a2) metadata confirms CFFI identity/license, not the native build dependency. Do not infer native security from outer package status. System libmagic and separate scanner binaries also remain open.

**License scope.** All twelve new wheels have notice candidates and declared notice paths; review preserves the upstream files. The exact mypy and Ruff source licenses contain third-party terms in addition to MIT, greenlet MIT/PSF terms are explicit, and the msgpack wheel has a 614-byte COPYING notice corresponding in length/content description to [the source release's Apache notice](https://github.com/msgpack/msgpack-python/blob/a284599c6e2ddb71459f3457a846022d3774ac30/COPYING) (not full Apache text; source blob `f067af3aae15a5b494f0eeb15a7064c176e30fd5`). Earlier pip-requirements-parser vendored license annex, python-debian GPL text, HTTPX2 mixed-license attribution and vendor/native distribution obligations remain recorded issues. Proposed distinction: separately invoked dev-only tools, no redistribution of candidate wheels or bundled tools; keep exact notices, recover applicable source license texts and preserve attribution before distribution. This is not a legal clearance or accepted deferral. No unknown license may be treated as cleared. Confirm concrete applicable obligations before execution/adoption as required, retain release gates.

**CI isolation is the immediate execution blocker.** On the exact Ubuntu 24.04 hosted runner the pre-existing `/usr/bin/bwrap` was absent; unprivileged `unshare -Urn /usr/bin/true` failed writing `/proc/self/uid_map` with EPERM. `unshare` SHA-256 `a23c8863860669003dc4660039fe642f5795c8c2195898ebc5d01afa1ac3d11c`, `setpriv` SHA-256 `62ec0120791f3afcfb689fed52384ec2b0accc6e118a6b9a1d6fcfa7450aaf37`. The synthetic parent/child network/filesystem/capability negative probes could not run. No sudo, security setting changes, package installation, privileged workaround, new image or candidate execution. The static job's success is not a confinement result. Need a separately reviewed existing isolation mechanism/runner with actual successful parent/descendant negative probes and only synthetic state; do not run the affected tests or build on this unconfined runner. Prefer a bounded build-only stage using the previously reviewed six pure-Python build wheels and a proven confinement mechanism, before bringing runtime and engineering tools into scope. Material unresolved risks block their execution; any eligible nonblocking deferral must be explicitly scoped, owner-approved, expire or be revisited before broader use, and not count as a pass. Actual lock/build/consumer constraints, D08 tool/scanner adoption, pip-audit, applicable foundation and target install gates remain open. No version/policy/product changes, no live access or release; T02 remains open. Temporary spike collectors/workflow removed from proposed integration tree; run logs remain subject to retention.



#### Synthetic hosted-runner confinement follow-up — 2026-12-31

The preceding Ubuntu 24.04 failure remains valid. Reuse its static Linux receipts; no new wheels or advisory identities were collected. [Preflight run 53012305498](https://github.com/ottnorml/patrickwerz_wiso-steuer-web-mcp/actions/runs/53012305498), revision `e5b68ed64fc583743b2f11f27b9ed467f558465b`, checked only existing unprivileged tools on two alternate hosted runner images (no checkout, token permissions empty, no acquisition or privilege escalation). Ubuntu 22.04 job 164144889419: kernel 6.8.0-1077-azure, system Python 3.10.12, UID 1001, generic user/mount/net/IPC/PID namespace creation succeeded, bubblewrap absent; no filesystem confinement established. Ubuntu 26.04 job 164144889119: kernel 7.0.0-1024-azure, system Python 3.14.4, UID 1001, generic unshare failed with EPERM writing uid_map, but pre-existing bubblewrap was present. Both preflight jobs exited 1 deliberately; neither was a full confinement test.

[Direct bubblewrap run 53012578114, job 164145811720](https://github.com/ottnorml/patrickwerz_wiso-steuer-web-mcp/actions/runs/53012578114/job/164145811720), exact [revision `ee6a2540fb2df693147388f04181c54c2843b121`](https://github.com/ottnorml/patrickwerz_wiso-steuer-web-mcp/commit/ee6a2540fb2df693147388f04181c54c2843b121), succeeded at 17:57 UTC on Ubuntu 26.04 x86_64. Pre-existing bubblewrap 0.11.1 SHA-256 `a85b0ff8664c52ab923e0daf7e20cbc394272cd3831cc492ab144105d8091361`, setpriv SHA-256 `7c38c9cb41cb70e03347c8eba5ed61e5faf827bded38ca6cd8bf9c2236949d5d`, system CPython 3.14.4 executable SHA-256 `be9a2a5eada8c89c1c399fdfb8397179e877c20d8db0739c802f726d4d0e69fd`. The launcher used env -i, setpriv --no-new-privs before bubblewrap, --unshare-all --unshare-user --disable-userns --die-with-parent --new-session --cap-drop ALL, a read-only system /usr and synthetic input mount, separate proc/dev/tmp and synthetic home; no runner workspace, Docker socket, host home or credentials mounted. Exact inline launcher and probe are at the tested revision. Both parent and child independently reported nonroot, zero effective/permitted/inheritable/bounding/ambient capabilities, no_new_privs, distinct net/mount/PID namespaces, denied writes to synthetic read-only input, absent outside canaries and specified host paths, no extra descriptors 3–127, loopback-only interfaces and denied IPv4/IPv6 connections to reserved documentation addresses, and denied nested user namespace creation. Synthetic scratch writes succeeded; both outside canaries remained unchanged. No candidate package installation, import, build hook, product execution, browser download, real data or WISO call. No sudo, security-policy modification or privileged daemon.

This is positive bounded synthetic confinement evidence, not proof for arbitrary code or the final minimal candidate jail; the read-only system /usr mount was deliberately used for this probe. It does not replace the selected Linux CPython 3.12.3 graph or the macOS ARM64 target. The next narrow stage is a clean build-only CI experiment with the already reviewed six pure-Python build wheel identities and separately approved exact acquisition/execution, immutable source and candidate manifest, reviewed actual runner/interpreter/launcher and fresh advisory/notice evidence as applicable. Re-run the process and descendant negative probes inside the actual execution boundary before build imports; stage only reviewed inputs, no network or private state, and compare the resulting wheel metadata and digest with prior build evidence. If using a different pre-existing engineering interpreter, reconcile its actual marker graph and platform/artifact compatibility before approval; do not silently substitute it. No standalone verifier, new dependency graph, browser or runtime test execution in this stage. Product and foundation gates remain open, and actual lock/consumer constraints, scoped runtime/engineering artifact review and installed target tests remain required. The temporary workflow is removed from the proposed integration tree.


#### Authorized isolated CI candidate build — 2027-01-01

The owner separately approved the six previously reviewed build wheels, their exact hash-bound reacquisition, actual environment reconciliation, repeated isolation checks and candidate wheel build only. No runtime execution, browser download or live access. [Spike evidence run 53138894718, job 164551915777](https://github.com/ottnorml/patrickwerz_wiso-steuer-web-mcp/actions/runs/53138894718/job/164551915777) completed successfully at approximately 12:32 UTC on exact [workflow revision `6294cb354f66f525b11b55ce30e37711c909c5e2`](https://github.com/ottnorml/patrickwerz_wiso-steuer-web-mcp/commit/6294cb354f66f525b11b55ce30e37711c909c5e2`), workflow blob `2d72dff8a045d00a8f2f5c4855500e67207f6762`, using the stable workflow identity. Checkout action pinned to the previously reviewed SHA, contents read only, credential persistence disabled, exact source revision `c5bed5e1c81cfb9e90f381c8c6793887b1b1f7d7`. The ten-file build input projection (seven package sources, README, LICENSE and historical manifest) matched the independently retained historical file SHA-256 values before applying the exact approved candidate-only manifest transform; staged candidate SHA-256 `f3b08c0b4bf753bd660fe8aa7e6086094bd657f6e859ace3833060d59bf8eeb7`. Static TOML check confirmed Hatchling, the single package selection, no custom hook/plugin or dynamic build configuration. No tracked product manifest change.

Environment: Ubuntu 26.04 x86_64, system CPython 3.14.4, bubblewrap 0.11.1 and setpriv, all three executable hashes matched the successful synthetic probe above. Independently checked retained exact METADATA requirements with a pre-existing PEP 508 parser against Linux CPython 3.14.4 before CI: five active edges from Hatchling, no selected extras, the tomli edge for Python <3.11 inactive; same six pinned pure-Python build identities as the earlier 3.13.5 environment. CI required all six exact METADATA digests, tags and complete prior wheel hashes before staging. This is a reconciled build-only graph, not a Linux 3.14 runtime graph, a new product Python floor or a macOS compatibility claim.

Pre-execution acquisition used only the six approved exact public PyPI release listings/files, verified TLS, no redirect/proxy, bounded JSON/ZIP reads, exact filename/length/hash, safe paths and complete RECORD coverage. All six files (372908 bytes, 177 hashed RECORD rows) matched the previously recorded build wheel digests, contained the expected license/notice files, and had no detected native/executable or startup files, relocation data or bytecode files. Exact bytes preserve the earlier origin, capability and license review; no new verifier toolchain. Fresh OSV query at `2027-01-01T12:32:39.880147+00:00` sent only six public PyPI names/versions, zero affected identities, request SHA-256 `38723a165fdb479854b11b9c50d36755b8ed87d71bcf4987595f245cbc879e3b`, response SHA-256 `e7e00f5759742ba9322ec6db4bd44d79d245d9831a06655a80cdb93e39c27928`. This is limited build-scope advisory evidence, not pip-audit or complete scanner/system/native/browser coverage. Staged the validated regular wheel members only after all six inspections, without a package installer or candidate imports. Build-only use; no redistribution of build tools, no claim of license clearance for other graphs.

The actual build boundary used the same no-new-privs and unprivileged bubblewrap namespace/capability flags as the successful probe, with a narrower read-only system mount: only CPython 3.14.4, its stdlib and system native library directories, unshare for the negative probe, synthetic input and the read-only staged source/deps. No checkout mount, other Python package environment, runner cache/home/credential mounts or Docker socket. Scratch HOME/tmp and a dedicated output directory; stdin /dev/null, isolated Python -I -S, 90-second wall timeout, bounded CPU, address space, output file size and descriptors. The parent (actual build process) and child passed the prior nonroot, zero-capability, no_new_privs, changed net/mount/PID namespaces, absent host paths/canaries and extra descriptors, read-only synthetic input, network denial and nested-user-namespace denial checks. Parent additionally checked source/deps not writable, no external site/dist-packages, exact manifest digest and installed-metadata projection of only the six build dependencies before adding /deps and importing Hatchling. Both outside synthetic canaries unchanged. Only direct PEP 517 build_wheel called; no source imports or runtime package installation.

| Candidate output | Result |
| --- | --- |
| Filename | `wiso_steuer_mcp-0.1.0-py3-none-any.whl` |
| Size | 47,083 bytes |
| SHA-256 | `380b0a2757f612db0de7c20c9e8fdb31caee1a25bf2107de6d15e604aed47747` |
| RECORD | 11 hashed rows, full file coverage |
| Comparison | All 12 member hashes and full archive SHA-256 equal the earlier independently reproduced candidate |
| METADATA / entry points | `ce50c9eba300ec67f7350a11039f917b08afc3849555c3b39929b4d2486fa15b` / `5bcc07146ffadac2cf9c14b30832b28ddac151fdef4ca05aa48c4b61392d839b`, both identical |

Independent review of structured job receipts reconciled all six filename/hash/size entries against the original manifest, exact output hash, member count and comparison, probe records and stage order. This extends the candidate wheel build and bounded isolation evidence across two Linux interpreter environments. It is not universal confinement, actual installed CLI/MCP/browser compatibility, a retained CI wheelhouse or a released artifact; scratch outputs were removed and no artifact upload performed. No runtime import, browser, WISO, credential/state access, sdist, uv lock/sync, consumer install or regression suite. The temporary workflow is removed from the proposed integration tree. The T02 resolution gate and applicable T03 foundation remain open: reconcile the intended actual engineering runtime graph and material outstanding findings, review/pin actual uv and mandatory scanner inputs and create/verify the lock and consumer/build constraints; require the applicable scoped execution authorization and demonstrated confinement before runtime/engineering code execution. No new standalone verifier or recursive review needed for this successful build.


#### Final engineering-platform metadata delta — 2027-01-01

[Run 53141800366, job 164561053179](https://github.com/ottnorml/patrickwerz_wiso-steuer-web-mcp/actions/runs/53141800366/job/164561053179), exact workflow revision `650747c2a132027516c8d829764d16289203d68a`, workflow blob `641c0cddef6c8ff7dc2f0c868aa86e93c34bef23`, succeeded on Ubuntu 26.04 x86_64, CPython 3.14.4 (same executable SHA-256 as the successful candidate build), glibc 2.43, pre-existing system packaging 26.0 (parser digests in log). At `2027-01-01T12:59:17.383545+00:00`, query only 15 exact previously reviewed public PyPI release listings, with no redirects/proxies, bounded JSON, duplicate-key rejection and actual runner tag/Requires-Python checks. No checkout, token permissions empty, no candidate bytes downloaded or candidate tools run. All 15 release Requires-Dist metadata digests match the preceding Linux 3.12.3 listing records. All 15 release vulnerability arrays empty at observation time, not an installed/native or complete advisory audit.

Retain four exact Linux files (ast-serialize, cryptography, Playwright, Ruff; all filename/length/hash and supported tags confirmed). Together with the 67 previously reviewed universal files this yields 71 reusable static receipts. The 11 replacement file candidates below preserve all release identities and use normal CPython 3.14 x86_64 wheels, not free-threaded or foreign platform files. The actual file bytes and METADATA remain unverified. No new resolution or version change.

| Replacement wheel | Bytes | Published SHA-256 |
| --- | ---: | --- |
| `cffi-2.1.1-cp314-cp314-manylinux2014_x86_64.manylinux_2_17_x86_64.whl` | 221525 | `b0431303acaea1089ad4b3e9ce4e6518193def1118d4073ca848635ee4ea2e96` |
| `charset_normalizer-3.5.3-cp314-cp314-manylinux1_x86_64.manylinux_2_28_x86_64.manylinux_2_5_x86_64.whl` | 257076 | `ee9de080e8d6221bbe4ba2667367b1cee0f47a53f60ffc5e431b698cd2f2b214` |
| `coverage-7.18.1-cp314-cp314-manylinux1_x86_64.manylinux_2_28_x86_64.manylinux_2_5_x86_64.whl` | 266651 | `163e0836e1f2539060f78aea4053597990cefb2a86ce98eb800704de3f7be80a` |
| `greenlet-3.5.6-cp314-cp314-manylinux_2_24_x86_64.manylinux_2_28_x86_64.whl` | 670773 | `9a09d59bef1db94f384b5bcc2d523694d338f3df6b757aeeaf7baca5d0c0be88` |
| `librt-0.17.0-cp314-cp314-manylinux2014_x86_64.manylinux_2_17_x86_64.manylinux_2_28_x86_64.whl` | 613660 | `de7dd4d3ec15cf15299cd30839773f58d6dc109a057cb2c797bb11fba478721b` |
| `markupsafe-3.0.4-cp314-cp314-manylinux2014_x86_64.manylinux_2_17_x86_64.manylinux_2_28_x86_64.whl` | 23049 | `a8e9f292fcda89b324f2f5c91d13f1424a153e40fc2756f38ee23b15835ff300` |
| `msgpack-1.2.4-cp314-cp314-manylinux2014_x86_64.manylinux_2_17_x86_64.manylinux_2_28_x86_64.whl` | 465078 | `5d65b791ce4283e02b6267742ad540899155e1b32887b9cbdda47f38f5a076b5` |
| `mypy-2.5.0-cp314-cp314-manylinux2014_x86_64.manylinux_2_17_x86_64.manylinux_2_28_x86_64.whl` | 15266867 | `605d38296399a280a6cd59a9adcaa5d07559895b165b097ba38a5aa2dc9ea1ca` |
| `pydantic_core-2.50.5-cp314-cp314-manylinux2014_x86_64.manylinux_2_17_x86_64.whl` | 2269323 | `88b543705849d0c59343f97c38296dbf59eb7b3c9565bd4fe1ed638ba38da5ed` |
| `rpds_py-2026.12.2-cp314-cp314-manylinux2014_x86_64.manylinux_2_17_x86_64.whl` | 371393 | `94f02e36e78c3da7d0b2121d5ceb98602c459f3ff73da535482ebf8d1579b60b` |
| `tomli-2.5.0-cp314-cp314-manylinux2014_x86_64.manylinux_2_17_x86_64.manylinux_2_28_x86_64.whl` | 283228 | `7ac2027d37c3afbdf4bdd377f2676f6f1d2122a5be1f1137b49dced590b37e75` |

Total 20708623 bytes. Listing metadata and digest receipts are available at the run revision. These eleven exact identities, not arbitrary package upgrades or source builds, bound any separately proposed delta acquisition.

Select standalone tool candidates from official GitHub release metadata: retain uv 0.14.0 from the observed macOS resolution, and the stable published releases for the three required scanners at observation time. No archive bytes acquired, no commands run, no release authentication, archive/native/license or advisory clearance inferred. GitHub API release-asset SHA-256 is a published digest, not a local verification.

| Tool / tag | Exact Linux release asset | Bytes | Published SHA-256 |
| --- | --- | ---: | --- |
| [astral-sh/uv 0.14.0](https://github.com/astral-sh/uv/releases/tag/0.14.0) | `uv-x86_64-unknown-linux-gnu.tar.gz` | 17300110 | `5ef099434875a9c9178db4c6d058b829f9b0619aaf9258ee38dec848acc216b9` |
| [gitleaks/gitleaks v8.30.1](https://github.com/gitleaks/gitleaks/releases/tag/v8.30.1) | `gitleaks_8.30.1_linux_x64.tar.gz` | 8230402 | `551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb` |
| [rhysd/actionlint v1.7.12](https://github.com/rhysd/actionlint/releases/tag/v1.7.12) | `actionlint_1.7.12_linux_amd64.tar.gz` | 2353908 | `8aca8db96f1b94770f1b0d72b6dddcb1ebb8123cb3712530b08cc387b349a3d8` |
| [zizmorcore/zizmor v1.34.0](https://github.com/zizmorcore/zizmor/releases/tag/v1.34.0) | `zizmor-x86_64-unknown-linux-gnu.tar.gz` | 10230636 | `00033f081cb32597a3b65c1eb127d463fa2ea3a568ff3f0c0a0b7eeb4c0fed50` |

Four archive candidates total 38115056 bytes. These are proposals for the required D08 tools, not approved pins for execution. Existing Python tool versions remain the reviewed engineering inventory. Reuse the successful candidate build and synthetic isolation; do not repeat unrelated investigation. Next obtain narrowly scoped acquisition approval for these exact delta files and tool archives, review their actual contents and applicable material findings (including the previously identified native and notice issues), then separately approve only the necessary reviewed resolution/locked provisioning and synthetic checks. Reacquire previously inspected files only as required for actual provisioning, with exact hashes and separate bounded approval; no assumption that CI retained a wheelhouse. Use official release sources, no browser or optional verifier, no new versions unless an actual blocker warrants review. Actual lock, constraints, installed inventories, applicable regular checks and T02/T03 gates remain open. No live access or product execution authorized. Temporary metadata workflow removed.


#### Authorized final engineering artifact delta — 2027-01-01

Owner separately approved only the eleven exact CPython 3.14 Linux wheel files and four exact tool archives in the preceding tables, hash-bound acquisition and targeted static inspection; no candidate execution or live access. [Run 53143181743, job 164565357167](https://github.com/ottnorml/patrickwerz_wiso-steuer-web-mcp/actions/runs/53143181743/job/164565357167), exact workflow revision `9b07e562ddcf68d0d5814d11bedeb2a101b2a5da`, workflow blob `2eaf04520ca330d336f7d0cb1b0af20354641928`, succeeded on Ubuntu 26.04, CPython 3.14.4 x86_64, glibc 2.43, interpreter SHA-256 matching the previously demonstrated build boundary. At 13:11 UTC, used only standard library and the pre-existing OS packaging parser under -I -S, synthetic home, empty token permissions, no checkout. Bounded HTTPS PyPI exact release and artifact retrieval, official GitHub exact tag/asset ID and digest recheck, bounded explicitly permitted HTTPS release-asset redirects, no proxy; duplicate JSON, ZIP/TAR path/type/size/coverage and hash checks. Positive and negative archive fixtures passed. No candidate archive extraction, installation, import, binary execution, browser download, private data or WISO call.

All eleven wheel filenames, sizes and SHA-256 match the preceding exact approved metadata receipts (20,708,623 bytes). All 1,761 hashed RECORD rows verified; all actual wheel tags and Requires-Python compatible with the observed interpreter, actual normalized Requires-Dist sets match the prior unchanged release metadata. 15 notice candidates, 257 native/executable candidates; seven provenance documents retrieved, four exact-file HTTP 404 responses, no cryptographic verification. The only detected startup path is the already reviewed Coverage.py 205-byte `a1_coverage.pth` with unchanged digest. Preserve sanitized startup and do not accept automatic startup of an unreviewed .pth. 82/82 selected Linux CPython 3.14.4 file identities now have static byte-integrity receipts (71 reused, eleven new), not installed or locked graph evidence.

| Replacement package | RECORD rows | METADATA SHA-256 | Provenance document SHA-256 or absent |
| --- | ---: | --- | --- |
| cffi | 30 | `558bafb9093a8e790175d9ecff9688382981d744877dad86fd6770db0f4dc918` | HTTP 404 |
| charset-normalizer | 20 | `e2670ffc491022ebfae4daab957be0b54fdde29dabbdfea1e104c58d664f98e3` | `ff6e662554d6622b7bbd46c5e60521cd18e4c1321341285c784e6886a3ffb8f6` |
| coverage | 61 | `bd6c50e7099a64c0dae6544d623f9614e7cdb3a192bff649bdf7f25542c550f6` | `5b38d66ee2386f4b4205a41c912abc5962b4ebd17e2876e33c4a65e1c4a8ac5e` |
| greenlet | 98 | `b9b4cbbc1f3165e50fbc4696c433fe82b8a151fde65eede28fb6ec5efb3e1fab` | HTTP 404 |
| librt | 20 | `b4b1746db150f34ffdc85a88b43e6dc64e5cc77189e4c8cbffbeecb73a36ad77` | `a4f46d7837fb81c0b86d7241a88f170aea83f1fdc39b6a0217b94a9e44a31613` |
| markupsafe | 10 | `66767d76388ece15d49d50dafb655891ef5d868715e7128e7f7d737a70b353c4` | `29a61e88944e2da26646a9216be4e31eecc7098a33c5f9b599ec06e78365676a` |
| msgpack | 9 | `40c51f2c740b8ff4707b6745cb872cf1bb9a577032ffe30969761038a4e5e563` | `62d404ff3ab0a161351507d13e7425b3b95ad5688b79f06995720bac382920d1` |
| mypy | 1481 | `24652afe3528ff81018a8d9abff67d83487a7a39a69e0c62e88ff90b97835903` | HTTP 404 |
| pydantic-core | 10 | `e2974df53f117ed0aa9af6b0ca3de6ee75ec50e774cf8a7499c8f80eaca07b75` | HTTP 404 |
| rpds-py | 8 | `29ef46dfadedf8778ac2ac9fb52f8034d37d42496be438d737e29dd6d82d18d0` | `1786dcb1613b21da336ab027e9bc655d58c53bc2b9bf2695cb2e6078426307eb` |
| tomli | 14 | `0d7d3b46cb99dac60216978cebca446f9ec3a21fd3e1f9650086a2e373654e27` | `2528a1e9c7b8e33f219127e7039417246c4111303e23627b388b1e6d3c836d3b` |

All four exact tool archives (38,115,056 bytes) matched previously recorded release asset IDs, lengths and SHA-256. Safe regular TAR members, bounded total expansion, no link/device/sparse members or unexpected ELF executable name; five observed ELF64 little-endian x86_64 executables:

| Executable | Bytes | SHA-256 |
| --- | ---: | --- |
| `uv-x86_64-unknown-linux-gnu/uvx` | 331368 | `c009ed955b1ff234c2279e815c71f5e78281cb190b228cb91a215f39b095d917` |
| `uv-x86_64-unknown-linux-gnu/uv` | 38861440 | `e930174cfb1365088be3adfe0c11fc34bf7416696210a38d696fc028c9b0d001` |
| `gitleaks` | 21958840 | `88f91962aa2f93ac6ab281d553b9e125f5197bbbce38f9f2437f7299c32e5509` |
| `actionlint` | 6074530 | `c872d6db8c6bf83a8eaa704fc93999f027d55dffbc63b8a6abdccb47df5f4cd4` |
| `zizmor` | 39965976 | `88ff447b263e8df996edf41624405962d113aac9cb594599af6ee85c3012ae5b` |

No license file was included in the uv or zizmor archive. Official source release references resolved to immutable commits: [uv](https://github.com/astral-sh/uv/tree/5fa93ac02c84eea0a6dd6eb672562b94d79a75a6), [zizmor](https://github.com/zizmorcore/zizmor/tree/f5ced1a65273421fd535a4d5ff03e963f16b0747), [Gitleaks](https://github.com/gitleaks/gitleaks/tree/83d9cd684c87d95d656c1458ef04895a7f1cbd8e), [actionlint](https://github.com/rhysd/actionlint/tree/914e7df21a07ef503a81201c76d2b11c789d3fca). Source uv Cargo.toml blob `cf2a7dc95f9adfe85fc1f90921d042858524d390` declares MIT OR Apache-2.0; source LICENSE-MIT `7d8f45f7d4f2197af775bb33ffd89d2766b6f81d`, LICENSE-APACHE `261eeb9e9f8b2b4b0d119366dda99c6fd7d35c64`. Zizmor Cargo.toml blob `4178ada85229c9c79a76e0ba32d056f176150d0d` declares MIT; source LICENSE `491f2b2c09f25968b9554948aa7f9b33708aa23a`. Gitleaks and actionlint archive MIT license files present, source license blobs `3c270b36c539ca8fbc4cc1017d3cbb7be1e44bbc` and `69292aedc9113498e83d72e48d38894f9a2a2eb6`; observed source texts and archive file lengths consistent, not a byte comparison. Go build metadata markers present in both binaries, source go.mod blobs `a413f1db7da7392e681cdb5ac561451c07c23efe` and `3f25aac371514f75a662dccc113fcb76f825d5ef` declare respective module paths and Go 1.24.11/1.25.0 requirements; actual embedded Go toolchain version and module inventory not decoded. Preserve exact source notices with separately invoked tools, no redistribution; source/release correspondence is not signed provenance or native dependency clearance.

Current bounded OSV delta: 201 distinct queries (82 PyPI, 117 Rust registry identities from the replacement SBOMs and eight previously known pairs, two Go module identities as sent); zero returned affected PyPI or queried Go module identities, the same eight previously recorded Rust pairs returned findings, no new affected identity in this query. The 101-component Pydantic-core replacement SBOM SHA-256 `b66336f71a5ad8d4ec2a0573fd0270f7ebec7b98c06c51a635b6908a5622e544` differs from the CPython 3.12 variant; both known serde_json/url affected versions are declared in the new SBOM. The 17-component rpds-py SBOM digest `c18b4fe9ed584ef5bfa9e1296fd946ae282c2bc719b5961d7b69fc598174d348` is unchanged. No claim that all SBOM differences are understood or that these findings are unreachable. The query did not cover all tool-native dependencies or full Rust source locks. Request/response digests:
- 100 identities: `c929e43d07ec212bf07565800681f530fdc7f3d8ba7961f24d891388aa9e0c16` / `35f8752a201d05b417689fafbcea51e3e278d5ba24ae476659f2246e6b4fcf17`.
- 100 identities: `be18b2c3a2eedba97f023e3b3e71a34cc0d84a6727b6c9b2d8fc86c8149c2fc5` / `5ebcc5ab0d6ac8dd5aab1424224013bc60dc950fcaddf5803472d5ee7cc2afb3`.
- 1 identities: `ef83002cdcd8d16ee38e3ba8cbe578b7e4d7bf029f5351e8615254ddae1dca70` / `a0460b2895f6918d679db4ec8ceaa94dc85b501d9060c02839d05e919aac5e31`.

Targeted public vendor review: uv 0.14.0 is outside the affected ranges of the published [ZIP differential](https://github.com/astral-sh/uv/security/advisories/GHSA-vjvj-3m3f-fgmm), [emSign certificate](https://github.com/astral-sh/uv/security/advisories/GHSA-hq85-5cpj-mr62), [Windows wheel path](https://github.com/astral-sh/uv/security/advisories/GHSA-2cv4-cqwr-gwf7), [entry-point write](https://github.com/astral-sh/uv/security/advisories/GHSA-4gg8-gxpx-9rph) and [RECORD deletion](https://github.com/astral-sh/uv/security/advisories/GHSA-pjjw-68hj-v9mw) advisories inspected. Zizmor's [release notes](https://github.com/zizmorcore/zizmor/blob/main/docs/release-notes.md#1280) identify its credential logging issue as specific to 1.27.0, not selected 1.34.0. Public advisory index pages for zizmor, Gitleaks and actionlint could not be retrieved in this review; absence of findings is not established by that failure. No exhaustive vendor/native advisory clearance. Existing CFFI libffi identity, cryptography/OpenSSL, known Pydantic-core/Ruff/ast-serialize findings, separate libmagic and notice obligations remain applicable scope-specific review items. Resolve material findings before corresponding execution; only genuinely nonblocking items can be deferred with explicit owner acceptance, scope, rationale and downstream expiry. No recursive verifier.

**Next execution proposal:** preserve all reviewed version pins and exact Linux/macos artifact identities; use Ubuntu 26.04 / CPython 3.14.4 and the demonstrated unprivileged bubblewrap boundary. Obtain a grouped but conditional owner authorization for exact receipt-bound reacquisition as needed (82 selected Linux files, four reviewed tool archives, and only the recorded macOS target files when needed for resolution evidence). Split acquisition from execution, verify staged bytes and exact executable hashes; no shared/personal cache, no browser files or other versions. First isolate uv alone with synthetic inputs, no candidate imports/build hooks, no uncontrolled network; validate actual flags and derive real constrained resolution and separate build/consumer constraints, then a portable uv lock for the declared engineering target scope. A temporary offline wheelhouse or local index may be used for a bounded resolution experiment but an ephemeral file URL lock is not a portable result; reconcile source URLs, marker-selected graph and reviewed hashes rather than manually fabricate lock entries. Do not silently narrow the declared product Python floor or assert macOS support. Any additional required identity, source build or material unresolved risk stops the affected stage. Use verified existing build evidence for unchanged candidate inputs. Next separately confined docs/security and test groups, with actual applicable review and approved execution before import/collection; mandatory checks must actually pass, including introduced-history secrets and license attribution. Do not use the test phase to exercise real WISO, browser or session paths. T02 and T03 remain open; this is static evidence and execution preparation, not a gate pass. No merge authorization. Temporary workflow removed.


#### Authorized constrained uv resolution and candidate lock — 2027-01-01

Owner separately approved necessary hash-bound reacquisition of the exact reviewed artifacts and isolated uv 0.14.0 resolution/lock/constraints generation only. [Run 53155514208, job 164604110020](https://github.com/ottnorml/patrickwerz_wiso-steuer-web-mcp/actions/runs/53155514208/job/164604110020), exact workflow revision `4885a52966ec14b931dc348915d53443a05117eb`, workflow blob `f77d5314f0f24487b0ba8b0ffcb34e96a0ad807c`, succeeded on Ubuntu 26.04, x86_64, CPython 3.14.4 with the same verified interpreter/bubblewrap/setpriv executable digests as the successful candidate build. No checkout, token permissions empty. Reacquired only the 97 previously reviewed file identities (67 universal, 15 Linux and 15 macOS variants; 184,253,063 bytes), verified exact non-yanked PyPI listing filename/length/hash and official artifact URL, then SHA-256 of every wheel. No new identity, source distribution or package version. Reacquired only the approved uv archive; exact uv executable SHA-256 `e930174cfb1365088be3adfe0c11fc34bf7416696210a38d696fc028c9b0d001`; uvx not staged or executed, other scanner archives not reacquired. Receipt manifest digest `bc60aaee88b5f4b551834b9a3d50ee6973ac595790a1038fc3452d60d7f1c4b5`. No new full supply-chain audit; previously recorded material scope-specific findings remain.

Use the reviewed unprivileged bubblewrap confinement, no host workspace/cache/credentials or external network, synthetic HOME/tmp, bounded resources, read-only exact uv and curated index, scratch work/output. Parent and child negative probes passed before any uv execution; the only allowed service is a stdlib HTTP server bound to the private loopback interface, serving static allowlisted Simple API pages, exact original wheel paths and PEP 658 METADATA derived from hash-verified wheels. No external proxy or forwarding, no arbitrary source resolution. uv 0.14.0's documented [preview proxy-index feature](https://github.com/astral-sh/uv/blob/5fa93ac02c84eea0a6dd6eb672562b94d79a75a6/docs/concepts/indexes.md#proxy-indexes) mapped this local index to the original PyPI registry and artifact paths; this avoided a nonportable file-URL lock. The preview feature is limited to this experiment, not a required persistent service or product configuration. Actual uv version, lock/compile help and flags verified in the boundary. pip compile used no-config, no-build, no Python downloads, explicit interpreter/index and exact version constraints; lock used the explicit staged project configuration (no-config would not use it), sanitized empty environment apart from reviewed settings, same index and no-build/no-download flags. No package code, build hooks, runtime imports, environment installation, browser or WISO execution.

Actual separate uv pip compile resolutions succeeded for the historical three runtime roots (38), proposed four roots (40), and isolated Hatchling build root (6). The combined development lock resolved 80 external identities plus the editable local project; `uv lock --check` exited 0 in the same constrained environment. Exact artifact URLs, original SHA-256 hashes, size and selected identity set independently reconciled against the 97-file allowlist; lock contains 95 wheel entries (two build-only identities outside combined lock). No source distributions, loopback or file URLs in outputs. The engineering lock supports only normal CPython 3.14 on Linux x86_64 and macOS ARM64, with matching resolution/supported markers. This is a deliberate engineering scope, not a change to the product's declared >=3.12 floor or a macOS installed support claim. Runtime and build constraint compile used the observed Linux interpreter; output hashes include the reviewed macOS variants where applicable. No claim of actual consumer/tool installation.

| Generated text output | Bytes | SHA-256 |
| --- | ---: | --- |
| Candidate grouped pyproject.toml | 3390 | `18ddf37b6839428cff0def5c8de2589f9a3d5c789d0f415ba2f80e7698ad8757` |
| Historical baseline resolution (38) | 4259 | `19b81289cb44f27e02eb013a3815fc7374c8e43ac556dcdd548861f2ecb3d548` |
| Candidate runtime constraints (40) | 4634 | `fdd3ed7cbe3397f944249c177f0b9ac40cee6dcf5c648a0d41b40cc1cc898ef8` |
| Build constraints (6) | 622 | `7e6c3aa2a19801a67ba45a994d9bf50e8984ffd7740d3b70c3a642d04a620575` |
| uv.lock (81 packages, 80 external) | 43547 | `e374979d24bb34ac4b2840600a0b2e689a286cfd7497ee4e65fe2a798a6ea079` |

Exact text output receipts retained in the CI log, independently decoded and SHA-256 checked. Four intended tracked outputs copied byte-for-byte into separate draft [PR #12](https://github.com/ottnorml/patrickwerz_wiso-steuer-web-mcp/pull/12), exact head `0a3b6dfffd81ad2c817d835b526713571b6147fe`, base `c5bed5e1c81cfb9e90f381c8c6793887b1b1f7d7`: pyproject.toml, uv.lock, constraints/runtime.txt and constraints/build.txt. Verified repository content equals CI receipts; no source or workflow changes in that PR. Historical baseline output remains a diagnostic receipt, not a second consumer constraint. Candidate manifest has unchanged approved runtime/build shape (original candidate manifest SHA-256 `f3b08c0b4bf753bd660fe8aa7e6086094bd657f6e859ace3833060d59bf8eeb7`), same scripts and extras, PEP 735 test/docs/security groups, fixed reviewed graph constraints and separate build constraints. Previous byte-identical build evidence is for the original candidate manifest before the engineering configuration; the grouped manifest has not itself been rebuilt. No manual lock rewriting. No permanent mirror, binary cache or wheelhouse, no artifact upload; scratch inputs removed.

Actual constrained resolution evidence is now available for T02, and the proposed lock can underpin a subsequent minimum engineering foundation. Do not equate this with the completed T02/T03 gates: assess remaining applicable pre-execution supply-chain findings and scoped owner acceptance, demonstrate actual locked provisioning/installed inventory and consumer/build constraints as required, run the regular mandatory docs/license/secret checks and applicable T03 baseline/regression checks using reviewed tools in confinement. No unapproved execution or gate waiver. No merge authorization. The temporary workflow is removed from the proposed evidence integration tree.


#### Scoped execution readiness review — 2027-01-01

The actual lock at PR #12 head `0a3b6dfffd81ad2c817d835b526713571b6147fe` has a three-identity docs-only closure: ruamel-yaml 0.19.1, markdown-it-py 4.4.0, mdurl 0.1.2. All three are the exact universal wheel identities reviewed in run 52966575560, 228,262 bytes in total, 121 hashed RECORD rows, four license notice files, no detected native/executable members or startup hooks. The January 1 query of 82 PyPI identities returned no affected top-level package, including these three. Official [ruamel.yaml release](https://pypi.org/project/ruamel.yaml/0.19.1/) and [source repository](https://sourceforge.net/projects/ruamel-yaml/), [markdown-it-py 4.4.0 source](https://github.com/executablebooks/markdown-it-py/tree/08b742a244a729969f627d749039567b9f5789ed), [mdurl 0.1.2 source](https://github.com/executablebooks/mdurl/tree/596bf1c8752de45fa576a52c315d6d8cc5bb1a4e) corroborate package identity and intended parser capabilities; markdown-it-py publisher evidence remains unverified, the other two had exact-file provenance 404. No new acquisition. This is a narrow candidate scope, not a pass of a documentation validator. Bound inputs and aliases, safe YAML loading, disable HTML and external retrieval, validate only tracked regular files; do not install the runtime or enable unrelated groups.

New applicable scanner finding: [CVE-2026-124039 / GHSA-w4h6-9gpx-7gm5](https://github.com/advisories/GHSA-w4h6-9gpx-7gm5) concerns Gitleaks through 8.30.1 creating report files with default permissions, with potential credential disclosure. Exact release [cmd/root.go](https://github.com/gitleaks/gitleaks/blob/83d9cd684c87d95d656c1458ef04895a7f1cbd8e/cmd/root.go#L438-L501), blob `61a163efffe66c02f07fbcb8cee5189d1d43bbac`, confirms the conditional report writer and os.Create; report path defaults to empty. Proposed mitigation for the confined check: no --report-path, no verbose output or raw finding/report publication, --redact=100, umask 077, private scratch and synthetic canary test; capture bounded status and safe counts only. This avoids the identified report-file path, but must be verified before running the actual history scan, and does not resolve other applicable tool/Go/native coverage. Use trusted configuration, reject proposed allowlist exemptions, complete introduced history and baseline/changed tracked-tree scans. No actual Gitleaks execution or pass claimed.

The public release listings inspected on January 1 still show the existing pydantic/pydantic-core 2.14.4/2.50.5, Ruff 0.17.8 and cryptography 51.0.1 versions; no verified patched replacement wheel established. Retain the existing lock rather than speculate about replacements. The earlier RustSec triage remains applicable: actual vulnerabilities in serde_json/url, anyhow/crossbeam-epoch/rustix require scope-specific assessment; rand is an unsoundness advisory with specific reentrant logger/RNG conditions, paste an unmaintained informational advisory. The exact previously inspected pydantic-core paths do not establish exhaustive reachability. No real/untrusted runtime input, no automatic downgrade, no claim of clearance. Known OpenSSL/libffi/notice issues remain open for the affected scopes.

Proposed next grouped authorization, in order: (1) exact three-wheel docs environment and the same reviewed uv, synthetic parser/validator checks; (2) exact six-wheel grouped-manifest build and sdist, inspect metadata and constraints without importing product; (3) applicable standalone scanners in separate confinement after targeted remaining material findings/notice review and synthetic redaction/isolation probes; (4) only after applicable scope review and explicit nonblocking deferral decisions, provision the exact locked test/security sets, verify installed inventories before collection, run offline baseline and candidate tests with sanitized startup and descendant isolation. No material risk waiver, no new version or artifact identity, no unrelated recursive verifier, no browser/real data/WISO. Any unresolved material finding stops the affected stage, not independent pure-Python docs/build preparation. Actual mandatory checks, resolution gate decision and explicit integration approval remain required.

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
