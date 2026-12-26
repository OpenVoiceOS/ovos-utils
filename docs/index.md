# ovos-utils documentation
<!-- agent-hint
covers: the reading order of the ovos-utils docs
source: docs/*.md
generated: no
verify: python3 docs/check_examples.py
see: modules.md
-->

`ovos-utils` gives the shared helpers that OpenVoiceOS services, plugins and skills use.

```mermaid
flowchart LR
    T[test] --> F[FakeBus]
    S[OVOS service] --> L[LOG]
    S --> P[ProcessStatus]
    S --> M[metrics endpoint]
    S --> I[ServiceInstaller]
```

The [README](../README.md#install) has the install command and a first example.

## Pages

| Page | What you get there |
| :--- | :--- |
| [modules.md](modules.md) | Each module, its optional dependencies and the environment variables |
| [fakebus.md](fakebus.md) | How to test bus code with `FakeBus` and `AsyncFakeBus` |
| [events.md](events.md) | `EventContainer`, handler wrappers and the event scheduler interface |
| [log.md](log.md) | How to log with `LOG` and configure the log files |
| [ovos-logs.md](ovos-logs.md) | How to slice, list and shrink service logs |
| [process-utils.md](process-utils.md) | `ProcessStatus`, `RuntimeRequirements` and `PIDLock` |
| [service-installer.md](service-installer.md) | The bus messages and settings of `ServiceInstaller` |
| [media.md](media.md) | `MediaEntry`, `PluginStream` and `Playlist` |
| [utilities.md](utilities.md) | File, network, sound, thread, XDG, text, time and location helpers |
| [metrics.md](metrics.md) | How to time code and turn on the metrics endpoint |
| [prerelease-quirks.md](prerelease-quirks.md) | How the prereleases differ from release 0.8.5 |
