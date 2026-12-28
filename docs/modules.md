# Modules
<!-- agent-hint
covers: each module of ovos_utils, its optional dependencies and the environment variables
source: ovos_utils/*.py, ovos_utils/lang/, pyproject.toml
generated: no
verify: python3 docs/check_examples.py
see: fakebus.md
-->

This page lists each module of `ovos_utils`. Import only the module that you need. The package root also has `json_dumps()` and `json_loads()`, which use `orjson` when it is installed.

| Module | Holds |
| :--- | :--- |
| `ovos_utils.bracket_expansion` | `expand_slots()` for sentence templates. `expand_template()` is deprecated: use `expand` of `ovos-spec-tools`. See [utilities.md](utilities.md#text). |
| `ovos_utils.decorators` | `classproperty` and `timed_lru_cache` |
| `ovos_utils.device_input` | `InputDeviceHelper`: tells if a touch screen, a mouse or a keyboard is available |
| `ovos_utils.dialog` | `join_list()`. The dialog renderer and loader functions are deprecated: use `ovos-spec-tools`. `MustacheDialogRenderer.render()` keeps slot values verbatim and does not parse them as template syntax. |
| `ovos_utils.events` | `EventContainer`, `EventSchedulerInterface` and handler wrappers. See [events.md](events.md). |
| `ovos_utils.fakebus` | `FakeBus`, `AsyncFakeBus` and `FakeMessage`. See [fakebus.md](fakebus.md). |
| `ovos_utils.file_utils` | Resource lookup, vocabulary loading and `FileWatcher`. See [utilities.md](utilities.md#files). |
| `ovos_utils.geolocation` | Time zone, geolocation, reverse geolocation and IP lookups. See [utilities.md](utilities.md#location). |
| `ovos_utils.gui` | Checks for a display and for an installed, running or connected GUI |
| `ovos_utils.json_helper` | Dictionary merge, nested key access and commented JSON loading. `uncomment_json()` removes whole lines starting with `//` or `#` after indentation. It treats CR, LF and CRLF as line endings and preserves Unicode separators inside strings. |
| `ovos_utils.lang` | `translate_word()` and phoneme and viseme maps. Its two language tag functions are deprecated: use `ovos-spec-tools`. |
| `ovos_utils.list_utils` | `flatten_list()`, `rotate_list()` and `deduplicate_list()` |
| `ovos_utils.log` | `LOG`, `init_service_logger()` and `log_deprecation()`. See [log.md](log.md). |
| `ovos_utils.log_parser` | The parser and the `ovos-logs` command. See [ovos-logs.md](ovos-logs.md). |
| `ovos_utils.messagebus` | Deprecated. Import from `ovos_utils.fakebus` or `ovos_bus_client`. |
| `ovos_utils.metrics` | `Stopwatch` and `LatencyHistogram`. See [metrics.md](metrics.md). |
| `ovos_utils.network_utils` | IP address and connection checks. See [utilities.md](utilities.md#network). |
| `ovos_utils.oauth` | OAuth token and application databases, and token refresh |
| `ovos_utils.ocp` | Media player (OCP) enums and media types. See [media.md](media.md). |
| `ovos_utils.parse` | `fuzzy_match()`, `match_one()` and `match_all()`. See [utilities.md](utilities.md#text). |
| `ovos_utils.process_utils` | `ProcessStatus`, `RuntimeRequirements`, `PIDLock` and `MonotonicEvent`. See [process-utils.md](process-utils.md). |
| `ovos_utils.prometheus` | The opt-in `/metrics` endpoint and the plugin collectors. See [metrics.md](metrics.md). |
| `ovos_utils.security` | Self-signed certificates (deprecated), random keys, AES encryption and `sudo_exec()` |
| `ovos_utils.skill_installer` | `ServiceInstaller`. See [service-installer.md](service-installer.md). |
| `ovos_utils.skills` | `skills_loaded()` and `get_non_properties()` |
| `ovos_utils.smtp_utils` | `send_email()` and `send_smtp()` |
| `ovos_utils.sound` | `play_audio()` and `get_sound_duration()`. See [utilities.md](utilities.md#sound). |
| `ovos_utils.ssml` | `SSMLBuilder` |
| `ovos_utils.system` | systemd service control, and process, executable and screen checks |
| `ovos_utils.text_utils` | `camel_case_split()`, `remove_accents_and_punct()` and other text helpers |
| `ovos_utils.thread_utils` | Daemon threads, `wait_for_exit_signal()` and `threaded_timeout`. See [utilities.md](utilities.md#threads). |
| `ovos_utils.time` | `now_local()`, `now_utc()` and time zone conversions. See [utilities.md](utilities.md#time). |
| `ovos_utils.xdg_utils` | XDG base directory paths. See [utilities.md](utilities.md#xdg-directories). |
| `ovos_utils.xml_helper` | XML to dictionary and dictionary to XML |

## Optional dependencies

The base install does not have these packages.

| Part | Needs | In `extras` |
| :--- | :--- | :--- |
| `gui`, `skills` and `device_input` | `ovos-bus-client` | yes |
| `skill_installer` | `ovos-bus-client` and `ovos-config` | yes |
| `oauth` | `ovos-config`; token refresh also needs `oauthlib` | yes |
| `smtp_utils`: `send_email()` | `ovos-config` | yes |
| `geolocation`: all lookups except `get_ip_geolocation()` | `timezonefinder` | yes |
| `parse`: each strategy except `SIMPLE_RATIO` | `rapidfuzz` | yes |
| `ocp`: stream extraction | `ovos-plugin-manager` | yes |
| `ocp`: `MediaEntry.mpris_metadata` | `dbus-next` | no |
| `security`: `encrypt()` and `decrypt()` | `pycryptodomex` | no |
| `security`: `create_self_signed_cert()` | `pyopenssl` | no |

## Environment variables

| Variable | Read by | Default | Effect |
| :--- | :--- | :--- | :--- |
| `OVOS_DEFAULT_LOG_NAME` | `LOG` | `OVOS` | The logger name |
| `OVOS_DEFAULT_LOG_LEVEL` | `LOG` | `INFO` | The log level, until `init_service_logger()` reads the config |
| `OVOS_CONFIG_BASE_FOLDER` | `LOG`; `PIDLock` through `ovos-config` | `mycroft` | The folder name under the XDG state directory (`LOG`) and under the system temp directory (`PIDLock`) |
| `OVOS_METRICS_ENABLED` | `ovos_utils.metrics` | `false` | `1`, `true`, `yes` or `on` turns on the histograms and the endpoint |
| `OVOS_METRICS_HOST` | `ovos_utils.prometheus` | `127.0.0.1` | The address of the endpoint |
| `OVOS_METRICS_PORT` | `ovos_utils.prometheus` | `9474` | The port of the endpoint |
| `OVOS_BUS_MODERNIZE` | `FakeBus` | `true` | See [fakebus.md](fakebus.md#topic-bridges) |
| `OVOS_BUS_EMIT_LEGACY` | `FakeBus` | `true` | See [fakebus.md](fakebus.md#topic-bridges) |

---
[Home](index.md) · [Next →](fakebus.md)
