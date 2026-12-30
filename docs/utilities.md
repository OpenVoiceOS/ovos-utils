# Utilities
<!-- agent-hint
covers: the file, network, sound, thread, XDG, text, time and location helpers
source: ovos_utils/file_utils.py, ovos_utils/network_utils.py, ovos_utils/sound.py, ovos_utils/thread_utils.py, ovos_utils/xdg_utils.py, ovos_utils/parse.py, ovos_utils/bracket_expansion.py, ovos_utils/time.py, ovos_utils/geolocation.py
generated: no
verify: python3 docs/check_examples.py
see: metrics.md
-->

This page describes the helper modules that skills, plugins and services use most.

## Files

`ovos_utils.file_utils` finds files and watches them.

| Function | Does |
| :--- | :--- |
| `get_temp_path(*parts)` | Returns a path in the system temp directory and creates nothing |
| `get_cache_directory(folder)` | Creates and returns a cache directory. On Linux, `memory_tempfile` puts it in RAM when installed. |
| `ensure_directory_exists(directory, domain)` | Creates a missing directory with mode `0777` |
| `to_alnum(skill_id)` | Replaces each character that is not a letter or a digit with `_` |
| `resolve_resource_file(res_name, config=config)` | Finds a resource file, or returns `None` |
| `read_vocab_file(path)` | Reads a `.voc` file and expands each line |
| `load_vocabulary(basedir, skill_id)` | Reads all `.voc` files under a directory |
| `read_value_file(filename, delim)` | Reads a two-column CSV file into a dictionary |
| `read_translated_file(filename, data)` | Reads lines and fills each `{key}` |

`resolve_resource_file()` looks for the path as given, then in `~/.mycroft/`, then in the `data_dir` of the config. The default `data_dir` is `/opt/mycroft`. Last, it looks in the `res` folder of `ovos-workshop`, `ovos-gui` and `mycroft`, when installed.

`load_regex_from_file()` always fails, and `load_regex()` fails on a directory that has `.rx` files. Both need a module that this package does not have.

### FileWatcher

```python
import os
from ovos_utils.file_utils import FileWatcher

path = os.path.expanduser("~/.config/mycroft/mycroft.conf")
watcher = FileWatcher([path], callback=print)
watcher.shutdown()
```

The callback gets the path of the changed file. It runs on the close event that follows a create or a modify event. With `ignore_creation=True`, a create event does not count.

A path can be a directory: then each file in it counts, and `recursive=True` adds its subdirectories. A file that does not exist yet is watched when its parent directory exists. A rename onto a watched file does not run the callback.

## Network

`ovos_utils.network_utils` checks addresses and connections.

| Function | Returns |
| :--- | :--- |
| `is_valid_ip(ip)` | True for an IPv4 or IPv6 address |
| `get_ip()` | The local IPv4 address, or `127.0.0.1` |
| `get_external_ip()` | The public address from a web service, or `0.0.0.0` |
| `is_connected_dns(host, port, timeout)` | True when a TCP connection opens |
| `is_connected_http(host)` | True when the server answers a `HEAD` request, with any status |
| `check_captive_portal(host, expected_text)` | True when the page does not hold the expected text |

With no `host`, `is_connected_dns()` tries the two DNS servers on port 53 with a 3 second timeout. It then ignores `port` and `timeout`. `get_external_ip()`, `is_connected_http()` and `check_captive_portal()` set no time limit.

With `ovos-config`, the `network_tests` section of `mycroft.conf` sets the servers. These are the defaults:

```json
{
  "ip_url": "https://api.ipify.org",
  "dns_primary": "1.1.1.1",
  "dns_secondary": "8.8.8.8",
  "web_url": "http://nmcheck.gnome.org/check_network_status.txt",
  "web_url_secondary": "https://checkonline.home-assistant.io/online.txt",
  "captive_portal_url": "http://nmcheck.gnome.org/check_network_status.txt",
  "captive_portal_text": "NetworkManager is online"
}
```

## Sound

`play_audio(uri, play_cmd=None, environment=None)` starts a player in the background. It returns the `Popen` object, or `None` on failure.

```python
from ovos_utils.sound import get_sound_duration, play_audio

process = play_audio("/path/to/sound.wav")
seconds = get_sound_duration("/path/to/sound.wav")
```

`play_audio()` selects the command in this order:

1. The `play_cmd` argument. A `%1` word in it is the file.
2. For an OGG, WAV or MP3 file, `play_ogg_cmdline`, `play_wav_cmdline` or `play_mp3_cmdline` of the config.
3. The first player that it finds: `play` (sox), `ogg123` for OGG, `pw-play`, `paplay` or `aplay` for WAV, `mpg123`.

When `tts.pulse_duck` is true, the player gets `PULSE_PROP=media.role=phone`.

`get_sound_duration(path, base_dir)` returns seconds. It reads WAV files itself and needs `ffprobe` or `mediainfo` for other formats. It uses `base_dir` for a path that starts with `snd/`.

## Threads

| Function | Does |
| :--- | :--- |
| `create_daemon(target, args, kwargs, autostart)` | Returns a daemon `Thread` |
| `create_killable_daemon(target, args, kwargs, autostart)` | Returns a daemon `KThread` that you can kill |
| `wait_for_exit_signal()` | Blocks until `SIGINT` or `SIGTERM`. Call it from the main thread. |

`@threaded_timeout(timeout)` runs a function on a thread. The default timeout is 5 seconds. After the timeout, the caller gets an `Exception`, but the function continues to run.

```python
from ovos_utils.thread_utils import threaded_timeout

@threaded_timeout(timeout=10)
def slow_operation():
    pass
```

## XDG directories

```python
from ovos_utils.xdg_utils import xdg_config_home

config_dir = xdg_config_home() / "mycroft"
```

| Function | Variable | Default |
| :--- | :--- | :--- |
| `xdg_config_home()` | `XDG_CONFIG_HOME` | `~/.config` |
| `xdg_data_home()` | `XDG_DATA_HOME` | `~/.local/share` |
| `xdg_cache_home()` | `XDG_CACHE_HOME` | `~/.cache` |
| `xdg_state_home()` | `XDG_STATE_HOME` | `~/.local/state` |
| `xdg_runtime_dir()` | `XDG_RUNTIME_DIR` | `None` |
| `xdg_config_dirs()` | `XDG_CONFIG_DIRS` | `/etc/xdg` |
| `xdg_data_dirs()` | `XDG_DATA_DIRS` | `/usr/local/share` and `/usr/share` |

The functions return `Path` objects, or lists of them. A variable counts only when it holds an absolute path.

## Text

```python
from ovos_utils.bracket_expansion import expand_slots
from ovos_utils.parse import match_one

name, score = match_one("kitchen lamp", ["kitchen light", "bed lamp"])
sentences = expand_slots("(turn|switch) on the {thing}",
                         {"thing": ["light", "fan"]})
```

`match_one()` returns the best choice and its score from 0 to 1. `match_all()` returns all choices, best first. For a dictionary of choices, they compare the keys and return the values. The default strategy is `SIMPLE_RATIO`. Install `ovos-utils[extras]` for the other strategies. If `rapidfuzz` is missing, requesting one of them raises `ImportError` with the strategy name. A custom `match_func` receives the requested strategy unchanged.

`expand_slots()` expands the `(a|b)` and `[optional]` parts, then fills each `{slot}` with each value.

## Time

| Function | Returns |
| :--- | :--- |
| `now_local(tz)` | The current time in `tz`, or in the configured time zone |
| `now_utc()` | The current time in UTC |
| `to_utc(dt)`, `to_local(dt)`, `to_system(dt)` | `dt` in UTC, in the configured zone, or in the system zone |

The configured time zone comes from `ovos-config`. Without it, it is the system time zone. A `datetime` with no time zone is read in the configured time zone.

## Location

| Function | Looks up |
| :--- | :--- |
| `get_geolocation(location, lang, timeout)` | A place name, with Nominatim of OpenStreetMap |
| `get_reverse_geolocation(lat, lon, lang, timeout)` | Coordinates, with Nominatim |
| `get_ip_geolocation(ip, lang, timeout)` | An IP address, with `ip-api.com` over plain HTTP ([#297](https://github.com/OpenVoiceOS/ovos-utils/issues/297)) |
| `get_timezone(lat, lon)` | The time zone of coordinates, with no network request |

The three network lookups return a dictionary with `city`, `coordinate` and `timezone`. The `state` is inside `city`, and the `country` is inside `state`. They keep results in a cache that is cleared each 600 seconds. A failed request raises `ConnectionError`, and an empty result raises `ValueError`.

---
[← Media types](media.md) · [Home](index.md) · [Next →](metrics.md)
