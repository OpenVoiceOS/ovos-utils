# ovos-utils
<!-- agent-hint
covers: what ovos-utils is, how to install it, and where each topic is documented
source: pyproject.toml, ovos_utils/fakebus.py
generated: no
verify: python3 docs/check_examples.py
see: docs/index.md
-->

`ovos-utils` is the shared utility library of OpenVoiceOS. It gives logging, process status, event helpers, file and network helpers, media types and XDG paths. It also gives a fake message bus for tests and the `ovos-logs` command. `ovos-core`, `ovos-workshop`, `ovos-bus-client` and `ovos-config` depend on it.

## Install

```bash
uv pip install --prerelease=allow ovos-utils
```

These pages describe the prereleases. Release 0.8.5 does not have `AsyncFakeBus` or the metrics endpoint, so the command needs `--prerelease=allow`.

Some modules need the `extras` extra. [docs/modules.md](docs/modules.md#optional-dependencies) names them.

```bash
uv pip install --prerelease=allow "ovos-utils[extras]"
```

## Quickstart

Test a bus handler with `FakeBus`, with no messagebus server:

```python
from ovos_utils.fakebus import FakeBus, FakeMessage

bus = FakeBus()

def on_utterance(message):
    print(message.data["utterances"])

bus.on("recognizer_loop:utterance", on_utterance)
bus.emit(FakeMessage("recognizer_loop:utterance", {"utterances": ["hello"]}))
```

```text
['hello']
```

## Documentation

| Page | What you get there |
| :--- | :--- |
| [docs/modules.md](docs/modules.md) | Each module, its optional dependencies and the environment variables |
| [docs/fakebus.md](docs/fakebus.md) | How to test bus code with `FakeBus` and `AsyncFakeBus` |
| [docs/events.md](docs/events.md) | How to track and remove bus handlers |
| [docs/log.md](docs/log.md) | How to log with `LOG` and configure the log files |
| [docs/ovos-logs.md](docs/ovos-logs.md) | How to slice, list and shrink service logs |
| [docs/process-utils.md](docs/process-utils.md) | How a service reports its state |
| [docs/service-installer.md](docs/service-installer.md) | How a service installs Python packages on request |
| [docs/media.md](docs/media.md) | The media entry and playlist types of the media player |
| [docs/utilities.md](docs/utilities.md) | File, network, sound, thread, text, time and location helpers |
| [docs/metrics.md](docs/metrics.md) | How to time code and turn on the metrics endpoint |
| [docs/prerelease-quirks.md](docs/prerelease-quirks.md) | How the prereleases differ from release 0.8.5 |
| [OVOS technical manual: Core Libraries](https://openvoiceos.github.io/beta-technical-manual/core-libraries/) | Where this library is in the set of OVOS libraries |

## Related projects

- [ovos-bus-client](https://github.com/OpenVoiceOS/ovos-bus-client): the real bus client that `FakeBus` stands in for.
- [ovos-config](https://github.com/OpenVoiceOS/ovos-config): gives the config values that `LOG`, `PIDLock` and `ovos-logs` use.
- [ovos-workshop](https://github.com/OpenVoiceOS/ovos-workshop): the skill framework that uses these helpers.

Report a bug as an issue on this repository.

## Credits

`ovos_utils/xdg_utils.py` has the copyright of Scott Stevenson. The file holds its permission notice.

## License

Apache License 2.0. See [LICENSE](LICENSE).
