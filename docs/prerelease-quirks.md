# Prerelease quirks
<!-- agent-hint
covers: the main behaviour differences between a dev prerelease and release 0.8.5
source: pyproject.toml, ovos_utils/dialog.py, ovos_utils/fakebus.py, ovos_utils/log.py, ovos_utils/events.py, ovos_utils/file_utils.py, ovos_utils/json_helper.py, ovos_utils/ocp.py, ovos_utils/skill_installer.py
generated: no
verify: python3 docs/check_examples.py
see: index.md
-->

This page lists the main differences between a `dev` prerelease and release 0.8.5. Read it before you report a bug on a prerelease. [CHANGELOG.md](../CHANGELOG.md) lists each change by version.

## Dependencies

- `ovos-utils` depends on `ovos-spec-tools` and `linguatag`.
- The `json_database` requirement is `json_database>=0.10`, so 1.x is accepted.
- The `rich` requirement is `rich>=13.7`, with no upper bound.
- `rapidfuzz` is a dependency of the base install. A match strategy never falls back to another scorer.

## Bus

- `AsyncFakeBus` is an asyncio form of `FakeBus`.
- `FakeBus` delivers both topics of a bridged pair. A test that counts deliveries can see a second call. See [fakebus.md](fakebus.md#topic-bridges).
- `FakeBus` reads the session before it calls the handlers.
- `FakeMessage` is the `Message` class of `ovos-spec-tools`. It rejects `data` or `context` that is not a dictionary.
- `EventContainer.remove()` removes only the handlers of that container.

## Services

- `ProcessStatus.unbind()` stops the status answers.
- `ServiceInstaller` reads `data["service_name"]` to select one service.
- `ovos_utils.prometheus` serves the opt-in `/metrics` endpoint. See [metrics.md](metrics.md).
- A deprecation warning is logged one time in a process, for the first caller only. Release 0.8.5 logs it at each call.

## Files and media

- `MustacheDialogRenderer.render()` keeps slot values verbatim instead of expanding template syntax inside them. Release 0.8.5 expands the formatted line, so template metacharacters in slot values are parsed as template syntax.
- `uncomment_json()` preserves U+0085, U+2028 and U+2029 in JSON strings. Release 0.8.5 treats them as line endings.
- A `FileWatcher` for one file reacts only to that file.
- `FileWatcher` accepts a file that does not exist yet, when its parent directory exists.
- `MediaEntry.length` is in milliseconds. In release 0.8.5, it is in seconds.

---
[← Metrics](metrics.md) · [Home](index.md)
