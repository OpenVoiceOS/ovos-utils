# Logging
<!-- agent-hint
covers: how to log with LOG, configure the log files and mark code as deprecated
source: ovos_utils/log.py
generated: no
verify: python3 docs/check_examples.py
see: ovos-logs.md
-->

`ovos_utils.log` gives `LOG`, a logger that needs no setup. All its methods are class methods.

```python
from ovos_utils.log import LOG

value = 42
LOG.debug("Value: %s", value)
LOG.info("Started")
LOG.warning("Watch out")
LOG.error("Something failed")
try:
    1 / 0
except ZeroDivisionError:
    LOG.exception("Unhandled exception")
```

Each line names the module, function and line of the caller:

```text
<date> <time> - OVOS - <module>:<function>:<line> - INFO - <message>
```

`LOG` creates one logger for each caller, at its first line. Threads that log from one caller for the first time at once share that logger, so each line prints one time.

`LOG("my-service")` sets the name for all later lines, the same as `LOG.name = "my-service"`.

## Start a service logger

Call `init_service_logger()` one time when your service starts:

```python
from ovos_utils.log import init_service_logger

init_service_logger("audio")
```

It sets `LOG.name` and reads the logging config of that service. Then `LOG` writes to the console and to `audio.log`, unless the log path is `stdout`. With `ovos-config` installed, it reads the config again when the config changes.

## Configuration

`LOG` reads the `logging` section of `mycroft.conf` through `ovos-config`:

```json
{
  "logging": {
    "log_level": "INFO",
    "logs": {
      "path": "/var/log/ovos",
      "max_bytes": 50000000,
      "backup_count": 3,
      "diagnostic": false
    },
    "audio": {
      "log_level": "DEBUG"
    }
  }
}
```

| Key | Default | Effect |
| :--- | :--- | :--- |
| `log_level` | `INFO` | The log level |
| `logs.path` | The XDG state directory plus `mycroft` | The log directory. The value `stdout` gives console output only. |
| `logs.max_bytes` | `50000000` | The file size at which the log rotates |
| `logs.backup_count` | `3` | The number of old files to keep |
| `logs.diagnostic` | `false` | Also logs the source bus message at debug level |

A section `logging.<service>` replaces the global `log_level`. When that section has no `log_level`, the level is `INFO`. The `logs` blocks do not merge: the most specific block gives all the values.

## Class attributes

| Attribute | Default |
| :--- | :--- |
| `name` | `OVOS` |
| `level` | `INFO` |
| `base_path` | `stdout` |
| `max_bytes` | `50000000` |
| `backup_count` | `3` |
| `diagnostic_mode` | `False` |

`OVOS_DEFAULT_LOG_NAME` and `OVOS_DEFAULT_LOG_LEVEL` change the first two defaults. `LOG.init(config)` sets the attributes from a `logs` dictionary. `LOG.set_level(level)` sets the level of all loggers. `get_logs_config(service_name)` returns the dictionary for one service.

## Deprecation warnings

```python
from ovos_utils.log import deprecated, log_deprecation

@deprecated("Use new_method() instead", "2.0.0")
def old_method():
    pass

def legacy_option():
    log_deprecation("The option is deprecated", "2.0.0")
```

The warning names the version and the first caller outside the module of the old code. A deprecated function, or a `log_deprecation()` line with a fixed message, gives its warning one time in a process. The warning names only the first caller. All warnings go to the logger `<LOG.name>.deprecation`, so you can filter them by name.

## Find log files

| Function | Returns |
| :--- | :--- |
| `get_log_path(service, directories)` | The log directory of a service. With `directories`, the first one that holds `<service>.log`, or `None`. |
| `get_log_paths(config)` | The global log directory and each `logging.<service>.path` value |
| `get_available_logs(directories)` | The names of the `.log` files, such as `audio` or `skills` |

`get_log_paths()` does not read `logging.<service>.logs.path`. `get_log_path()` does.

---
[← Events](events.md) · [Home](index.md) · [Next →](ovos-logs.md)
