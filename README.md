# Hermes Skill Write Guard

A Hermes plugin that restricts autonomous conversation-review skill writes to relevant, reusable knowledge while allowing native skill curation under separate, stricter ownership checks.

## Behavior

- Foreground requests are unchanged.
- Conversation review requires scoped prior skill use, blocks deletes and support-file removal, and rejects session-specific narration.
- Native curator requests are identified by the host-emitted platform and exact session, task, turn and API-request identities. Missing, mismatched or expired metadata retains the conversation-review policy.
- Curator mutations require existing opted-in local skills, excluding pinned, locked, essential, bundled, hub and external skills. Consolidation archives require an eligible distinct umbrella. Creation is subject to native validation; create an umbrella in a separate call before modifying it.
- Native read-before-write, archive, path and lock checks are not bypassed. Curator content transfers do not use conversation-specific text heuristics.

## Installation

Copy `__init__.py` and `plugin.yaml` into the Hermes user plugin directory under `skill-write-guard/`, enable the plugin, and reload the host according to its plugin lifecycle. Requires Hermes hooks `pre_api_request`, `pre_tool_call`, and `on_skill_lifecycle` and the native skill ownership API. Unsupported/missing request metadata fails closed to the original review policy.

## Tests

`python -m unittest discover -s tests -v`

The unit tests exercise identity scoping, expiry, review policy, curator eligibility, batch handling and hook registration. Native integration validation should run against the installed Hermes version before deployment.
