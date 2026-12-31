# Service installer
<!-- agent-hint
covers: the bus messages and settings of ServiceInstaller
source: ovos_utils/skill_installer.py
generated: no
verify: python3 docs/check_examples.py
see: media.md
-->

`ServiceInstaller` lets a service install and remove Python packages on a bus request. Each service can have its own installer, and a request can name one service. It needs `ovos-bus-client` and `ovos-config`.

## Example

```python
from ovos_bus_client import MessageBusClient
from ovos_utils.skill_installer import ServiceInstaller

bus = MessageBusClient()
bus.run_in_thread()
installer = ServiceInstaller(bus, service_name="my_service")
```

Then a client sends this message:

```json
{"type": "ovos.pip.install",
 "data": {"packages": ["my-package"], "service_name": "my_service"}}
```

Without `service_name`, each installer on the bus acts on the request. Call `installer.shutdown()` to remove the handlers.

## Turn it on

The installer refuses all requests until `allow_pip` is true in `mycroft.conf`:

```json
{
  "skills": {
    "installer": {
      "allow_pip": true
    }
  }
}
```

Then any client of the bus can install and remove packages.

| Key | Default | Effect |
| :--- | :--- | :--- |
| `allow_pip` | `false` | Allows install and uninstall |
| `constraints` | The `constraints-stable.txt` file of `ovos-releases` | A file path or URL, given to the install with `-c` |
| `allow_alphas` | `false` | Adds `--pre` to the install |
| `break_system_packages` | `false` | Adds `--break-system-packages` |
| `sounds.pip_error` | `snd/error.mp3` | The sound after a failure. The error `no packages to install` has no sound. |
| `sounds.pip_success` | `snd/acknowledge.mp3` | The sound after a success |

The keys are in `skills.installer`. The installer reads them at each request. A non-empty `config` argument of the constructor takes their place.

## Messages

| Topic | Direction |
| :--- | :--- |
| `ovos.pip.install` | Request |
| `ovos.pip.uninstall` | Request |
| `ovos.pip.install.<service_name>` | Deprecated request |
| `ovos.pip.uninstall.<service_name>` | Deprecated request |
| `ovos.pip.install.complete` | Reply |
| `ovos.pip.install.failed` | Reply |
| `ovos.pip.uninstall.complete` | Reply |
| `ovos.pip.uninstall.failed` | Reply |

A `failed` reply has `data["error"]` with one of these texts:

| Error | Cause |
| :--- | :--- |
| `pip disabled in mycroft.conf` | `allow_pip` is not true |
| `no packages to install` | `data["packages"]` is empty, for install and uninstall |
| `error in pip subprocess` | The operation failed |

The installer also emits `ovos.audio.play_sound` for the two sounds.

## What it runs

When `uv` is on the `PATH`, the installer runs `uv pip`. `uv` then selects the environment. Without `uv`, it runs `pip` with the Python of the service. It handles one package at a time and stops at the first failure.

Before an install, the constraints file or URL must be readable. An uninstall also reads it: a package that the file names is protected. When the file cannot be read or names no package, the installer refuses the uninstall.

A subclass can override `_on_install_complete()` and `_on_uninstall_complete()`.

---
[← Process utilities](process-utils.md) · [Home](index.md) · [Next →](media.md)
