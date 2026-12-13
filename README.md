# Hermes Skill Write Guard

[![CI](https://github.com/isyuricunha/hermes-skill-write-guard/actions/workflows/test.yml/badge.svg?branch=main)](https://github.com/isyuricunha/hermes-skill-write-guard/actions/workflows/test.yml)
[![Release](https://img.shields.io/github/v/release/isyuricunha/hermes-skill-write-guard)](https://github.com/isyuricunha/hermes-skill-write-guard/releases)
[![Python](https://img.shields.io/badge/Python-3.10%20to%203.14-blue)](#requirements)
[![Hermes Agent](https://img.shields.io/badge/Hermes-Agent-plugin-orange)](https://github.com/NousResearch/hermes-agent)

Keep your [Hermes Agent](https://github.com/NousResearch/hermes-agent) skill library focused on reusable knowledge, without preventing its native curator from consolidating overlapping skills.

Skill Write Guard adds a policy layer to autonomous skill writes. Conversation reviews can improve skills relevant to the task they reviewed, while the native curator can organize eligible skills under a separate policy. Direct user-requested changes remain subject to Hermes' own rules, not the additional restrictions of this plugin.

No core patches, extra runtime dependencies, API keys, or separate model are required by the plugin.

[Install](#install) · [How it works](#how-it-works) · [Usage](#usage) · [Configuration](#configuration) · [Security](#security) · [Troubleshooting](#troubleshooting) · [Changelog](CHANGELOG.md)

## Purpose and use cases

Prevent incidental task details from turning into persistent, redundant skills. Distinguish autonomous conversation-review writes from native curator consolidation and explicit user-directed maintenance.

Typical use cases:

- Reject incident-specific skill notes that would pollute a reusable library.
- Allow a background review to improve a relevant skill within its permitted scope.
- Consolidate overlapping skills through the native curator without conflating its policy with conversation learning.

## Features

| Area | What the plugin provides |
| --- | --- |
| Relevant skill learning | Background conversation reviews may update skills loaded in the relevant session or task, or skills created by that review. |
| Reusable knowledge | Rejects incident-shaped skill names, dated reference filenames, session identifiers, ticket references, appended update notes, and selected punctuation in review writes. |
| Native curator compatibility | Recognizes native curator requests using runtime metadata rather than model-provided arguments. |
| Consolidation | Allows the curator to edit eligible opted-in local skills and archive an absorbed skill into an existing eligible umbrella. |
| Protected skills | Denies curator mutations against pinned, locked, essential, bundled, hub-installed, external, or unmanaged existing skills. |
| Session isolation | Tracks skill usage by session/task and curator identity by session, task, turn, and API request. |
| Native safeguards | Does not bypass Hermes' read-before-write, locking, path validation, or archive checks. |
| User-directed changes | Leaves foreground skill operations unchanged by the plugin. |

## Install

### Requirements

- Hermes Agent 1.0.0 or a compatible later 1.x release with its native plugin manager, the `pre_api_request`, `pre_tool_call`, and `on_skill_lifecycle` hooks, and the native skill provenance and ownership APIs.
- A Hermes profile in which the plugin can run in the native plugin host.
- For LLM-assisted curation, a working model configured in Hermes.

The automated unit-test matrix covers Python 3.10 through 3.14. This does not imply support for every Hermes version running those Python versions. The installed Hermes runtime must expose the required contracts.

See the [Hermes plugin guide](https://hermes-agent.nousresearch.com/docs/user-guide/features/plugins) for general plugin management.

### Quick start

Install and enable the plugin in the target Hermes profile:

```bash
hermes plugins install isyuricunha/hermes-skill-write-guard --enable
```

Review Hermes' external-repository security notice before accepting. Restart or reload the plugin host at a safe time so existing processes use the new registration.

Verify installation:

```bash
hermes plugins show skill-write-guard
hermes plugins doctor skill-write-guard --ci
```

The native doctor should discover the plugin and register three hooks. The plugin does not introduce new agent tools, so no extra toolset needs to be enabled.

## How it works

Hermes uses an autonomous background review for conversation learning and a separate native curator for library maintenance. Both may run with background-review provenance, but their responsibilities differ.

```mermaid
flowchart TD
    A["Native skill_manage request"] --> B{"Background review?"}
    B -->|No| C["Native Hermes policy"]
    B -->|Yes| D{"Verified curator identity?"}
    D -->|No| E["Conversation review policy"]
    D -->|Yes| F["Curator eligibility policy"]
    E --> G{"Plugin permits request?"}
    F --> G
    G -->|No| H["Return policy refusal"]
    G -->|Yes| C
```

Passing the plugin policy means only that this plugin has not vetoed the request. Hermes retains final control of execution.

### Policy comparison

| Operation | Conversation review | Native curator |
| --- | --- | --- |
| Update a skill | Requires recorded relevant use or creation by the review. | Requires an eligible existing target. |
| Create a skill | Requires a reusable, class-level name and compliant content. | Native creation rules apply. |
| Write supporting files | Requires relevant use and topical filenames. | Requires an eligible existing target. |
| Remove supporting files | Blocked. | May proceed for an eligible target, subject to native checks. |
| Archive an absorbed skill | Blocked. | Requires a distinct, existing, eligible absorption target. |
| Delete without an absorption target | Blocked. | Blocked. |
| Content filters | Applied to the supported text fields. | Not applied to curator content transfers. |

Foreground operations are outside this policy matrix. The plugin does not replace the native Hermes skill-management policy.

## Usage

### Learn from a completed task

Ask Hermes to perform a task using a relevant skill. If its background review later identifies a reusable improvement, the plugin permits a qualifying update to that skill.

For example, a deployment skill may need a better verification step after a deployment task. The review should update the general rule, rather than save a dated account of the incident.

If the review tries to modify an unrelated skill, the plugin returns a refusal explaining why. A successful skill load in the background review alone does not establish prior conversation use.

### Inspect the curator

```bash
hermes curator status
hermes curator list-unmanaged
```

Review which skills are eligible before opting them into management. Existing external or manually maintained skills should not be adopted simply to increase curator coverage.

### Opt in an eligible skill

```bash
hermes curator adopt example-skill
```

Replace `example-skill` with a local skill you intend the curator to manage. Adoption is an explicit native Hermes operation and changes the skill's management provenance. It does not grant permission to modify protected skills.

### Preview and consolidate

Preview a consolidation pass:

```bash
hermes curator run --sync --dry-run --consolidate
```

Hermes describes dry-run as a report-only preview. The LLM is instructed not to mutate skills; use an isolated profile when testing against an unfamiliar runtime or model.

Run a real consolidation when you are ready to allow eligible library changes:

```bash
hermes curator run --sync --consolidate
```

A real run may also perform Hermes' automatic inactivity transitions. The plugin does not control those deterministic transitions. The synchronous flag waits for the LLM pass; large libraries can take considerable time.

### Inspect results and recover

```bash
hermes curator ledger
hermes curator list-archived
```

Hermes owns the audit ledger, snapshots, archives, and rollback operations. Review the generated report and ledger to confirm what changed.

Restore an archived skill using the native command:

```bash
hermes curator restore example-skill
```

Review `hermes curator rollback --help` before rolling back a snapshot or individual ledger entry. A snapshot rollback can replace the current skill library; consider changes made since the snapshot.

## Configuration

No plugin-specific configuration is required. It registers its policy hooks automatically when enabled.

To enable native LLM-assisted consolidation, configure Hermes itself:

```yaml
curator:
  consolidate: true
  prune_builtins: false
```

This example enables consolidation while leaving built-in pruning disabled. Preserve the other existing values in your Hermes configuration. Model selection, review cadence, and inactivity thresholds remain native Hermes settings.

### Protect individual skills

Use Hermes' native management controls:

```bash
hermes curator pin example-skill
hermes curator lock example-skill
```

Pinning prevents curator transitions; locking prevents native agent writes. This plugin additionally refuses curator content changes to pinned existing skills. Do not use these controls on a skill unless you intend the corresponding restrictions.

### Provenance and expiry

| Record | Scope | Retention |
| --- | --- | --- |
| Successful relevant skill loads | Session or task | 24 hours |
| Recognized curator API requests | Session, task, turn, and API request | 1 hour, up to 1,024 records |

These values are implementation constants, not user configuration settings. Records are kept in process memory and do not survive plugin reloads or process restarts. Missing, mismatched, or expired curator metadata retains the conversation-review policy when background provenance is available.

## Security

The plugin is a narrow policy hook, not a filesystem sandbox or general security boundary.

- Curator identity is derived from host-provided request metadata and native background provenance. Tool arguments cannot opt into curator privileges.
- Existing curator targets must be local, explicitly managed, and free of the protection flags checked by the plugin.
- The native skill manager still validates operations, including reads before writes, ownership, paths, locks, and archival behavior.
- Conversation-review content checks are lexical heuristics. They help prevent session-specific knowledge from accumulating, but do not verify factual accuracy or detect every sensitive string.
- The plugin does not intercept arbitrary file writes, terminal commands, direct filesystem edits, or the curator's deterministic inactivity pruning.
- If the native background-provenance API is unavailable, this plugin does not apply its additional background policy. Use a compatible Hermes runtime and validate installation before relying on it.
- The plugin stores no new credentials and makes no direct external API requests. Hermes may still send skill content to the model provider selected for native review or curation.

Keep important skills versioned, review native curator reports and snapshots, and test model or Hermes upgrades in an isolated profile. Never include secrets or private skill contents in public issue reports.

## Troubleshooting

| Situation | What to check |
| --- | --- |
| The plugin is not active | Run `hermes plugins show skill-write-guard` and the native Plugin Doctor. Verify the target profile and reload the plugin host. |
| Review says the skill was not used | Confirm it was successfully loaded in the relevant foreground session or task. Reading it only during background review does not qualify. |
| Curator changes are refused | Verify the skill is adopted, local, unlocked, unpinned, and not protected. Verify the Hermes runtime supplies the required request identity. |
| Archive is refused | Verify the absorption target already exists, is distinct from the source, and is eligible. Native read and archive restrictions still apply. |
| Curator has no candidates | Inspect `hermes curator status` and `hermes curator list-unmanaged`. Adopt only skills you want managed. |
| Run ends before a final report | Check native logs, model availability, command timeouts, and the ledger before retrying. Partial changes may already have been applied. |
| Model request fails | Check the configured native curator model, provider credentials and availability. The plugin does not manage providers. |

Report reproducible issues through [GitHub Issues](https://github.com/isyuricunha/hermes-skill-write-guard/issues), using sanitized output and the relevant Hermes and plugin versions.

## Update and removal

Update using the native plugin manager:

```bash
hermes plugins update skill-write-guard
```

Reload the plugin host or restart the gateway at an appropriate time after an update. Check [releases](https://github.com/isyuricunha/hermes-skill-write-guard/releases) for changes.

To suspend the additional policy:

```bash
hermes plugins disable skill-write-guard
```

Reload the host after disabling. Disabling does not undo previous native skill changes; Hermes' own rules remain in effect.

## Development

The plugin is implemented in `__init__.py`, declares its hooks in `plugin.yaml`, and has no additional Python runtime dependencies.

Run the standard unit tests from the repository root:

```bash
python -m unittest discover -s tests -v
```

The tests cover scoped review behavior, curator identity, expiry, argument spoofing, target eligibility, batch policy, and hook registration using synthetic data. They do not require model credentials.

With Hermes installed, validate runtime registration:

```bash
hermes plugins doctor . --ci
```

### End-to-end validation

Use an isolated Hermes profile with a configured curator model and the plugin enabled.

1. Create two overlapping disposable skills, each with a rule that must survive consolidation.
2. Adopt the two skills and create a separate unmanaged fixture.
3. Run `hermes curator run --sync --consolidate`.
4. Verify the report, native ledger, retained rules, archived source and unchanged unmanaged fixture.

This workflow has been validated with a real model and synthetic skills. The automated unit tests are not a substitute for this integration check.

### Releases

GitHub Actions runs the Python 3.10 to 3.14 test matrix before Semantic Release (`@semantic-release/core`) publishes a new version on the main branch. Conventional Commits determine the version change; the release process updates `plugin.yaml` and [CHANGELOG.md](CHANGELOG.md), creates the corresponding Git tag, and publishes a GitHub release.

Contributions should include focused tests and documentation for behavioral changes.

## Related projects

- [Hermes Agent](https://github.com/NousResearch/hermes-agent): native skill management, background review, curator, and plugin runtime.
- [Hermes Prompt Reload](https://github.com/isyuricunha/hermes-prompt-reload): refresh supported prompts and capabilities without resetting conversations.
- [Hermes Discord Server Admin](https://github.com/isyuricunha/hermes-discord-server-admin): native Discord administration tools for Hermes.

## Release automation

After the test jobs pass on `main`, the workflow runs `@semantic-release/core` with locked dependencies under `release/`. Conventional Commits determine the next stable version. A release updates the version stamps and changelog, then verifies the Git tag and GitHub release. CI and documentation changes alone do not require a version bump.

Run `node --test release/manifest.test.mjs` from the checkout root with Node.js 26 to check version handling without publishing. After a release, fast-forward a clean development checkout with `git pull --ff-only`. Update the installed plugin separately with `hermes plugins update skill-write-guard`.

If publication stops after a version commit, compare the tested commit, changelog, tag, Git notes and GitHub release before retrying. Restore only missing artifacts from the verified release commit. Never move a published tag.
