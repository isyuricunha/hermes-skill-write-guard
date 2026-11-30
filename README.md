# Hermes Skill Write Guard

[![CI](https://github.com/isyuricunha/hermes-skill-write-guard/actions/workflows/test.yml/badge.svg?branch=main)](https://github.com/isyuricunha/hermes-skill-write-guard/actions/workflows/test.yml)
[![Release](https://img.shields.io/github/v/release/isyuricunha/hermes-skill-write-guard)](https://github.com/isyuricunha/hermes-skill-write-guard/releases)

A Hermes plugin that restricts autonomous conversation-review skill writes to relevant, reusable knowledge while allowing native skill curation under separate, stricter ownership checks.

## Behavior

- Foreground requests are unchanged.
- Conversation review requires scoped prior skill use, blocks deletes and support-file removal, and rejects session-specific narration.
- Native curator requests are identified by the host-emitted platform and exact session, task, turn and API-request identities. Missing, mismatched or expired metadata retains the conversation-review policy.
- Curator mutations require existing opted-in local skills, excluding pinned, locked, essential, bundled, hub and external skills. Consolidation archives require an eligible distinct umbrella. Creation is subject to native validation; create an umbrella in a separate call before modifying it.
- Native read-before-write, archive, path and lock checks are not bypassed. Curator content transfers do not use conversation-specific text heuristics.

## Installation

Install directly with the native [Hermes plugin manager](https://github.com/NousResearch/hermes-agent):

```sh
hermes plugins install isyuricunha/hermes-skill-write-guard --enable
```

Review any security prompts before accepting. Reload plugins or restart the gateway at a safe time so running processes use the new hooks.

Verify installation:

```sh
hermes plugins show skill-write-guard
hermes plugins doctor skill-write-guard --ci
```

Update using:

```sh
hermes plugins update skill-write-guard
```

Requires Hermes hooks `pre_api_request`, `pre_tool_call`, and `on_skill_lifecycle` and the native skill ownership API. Unsupported or missing request metadata retains the original review restrictions.

## Releases

CI tests the plugin on Python 3.10 through 3.14. After tests pass on the main branch, Python Semantic Release applies Conventional Commits, updates the manifest version and changelog, creates a Git tag and publishes a GitHub release. See [releases](https://github.com/isyuricunha/hermes-skill-write-guard/releases).

## Tests

`python -m unittest discover -s tests -v`

The unit tests exercise identity scoping, expiry, review policy, curator eligibility, batch handling and hook registration. Native integration validation should run against the installed Hermes version before deployment.

For an end-to-end check, use an isolated Hermes profile with the plugin enabled and two adopted overlapping fixture skills. Run `hermes curator run --sync --consolidate` and verify the run report, the skill ledger, the preservation of both rules, and the archive of the absorbed skill. Include an unrelated, unmanaged fixture and verify that it remains unchanged. Do not use production skills as test fixtures.
