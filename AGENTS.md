# Agent instructions

Apply [CONSTITUTION.md](CONSTITUTION.md) and [CONTRIBUTING.md](CONTRIBUTING.md).

Load only task-relevant context through [specifications](specs/index.md) or
[documentation](docs/index.md). Resolve relevant requirements, acceptance,
tasks and decisions before changing behavior. Read affected code and tests;
stop on conflicting rules or unapproved consequential decisions.

Use synthetic fixtures; never access real tax data during ordinary development,
introduce tax-submission capabilities, or commit secrets. Report actual checks,
limitations and skipped checks. Preserve upstream compatibility and resolve
repository roles without assuming branch or remote names.

The runtime skill is a product artifact, not development guidance. Do not load
it unless the assigned change concerns runtime behavior. Do not merge,
rewrite shared history or publish without authorization.
