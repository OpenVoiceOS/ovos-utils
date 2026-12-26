# Process utilities
<!-- agent-hint
covers: how a service reports its state, holds a PID lock and declares runtime requirements
source: ovos_utils/process_utils.py
generated: no
verify: python3 docs/check_examples.py
see: service-installer.md
-->

`ovos_utils.process_utils` helps a service to report its state and a skill to declare what it needs.

## ProcessStatus

`ProcessStatus` holds the state of a service and answers status requests on the bus.

```python
from ovos_utils.fakebus import FakeBus, FakeMessage
from ovos_utils.process_utils import ProcessStatus, StatusCallbackMap

def on_ready():
    print("ready")

bus = FakeBus()
status = ProcessStatus("audio", bus=bus,
                       callback_map=StatusCallbackMap(on_ready=on_ready))
status.set_started()
status.set_alive()
status.set_ready()  # prints ready

reply = bus.wait_for_response(FakeMessage("mycroft.audio.is_ready"))
print(reply.data["status"])  # True
```

The default `namespace` is `mycroft`.

| Request | Answer on `<request>.response` |
| :--- | :--- |
| `<namespace>.<name>.is_alive` | `{"status": bool}`: true when the state is `ALIVE` or `READY` |
| `<namespace>.<name>.is_ready` | `{"status": bool}`: true when the state is `READY` |
| `mycroft.<name>.all_loaded` | The same as `is_ready` |

| Method | Sets state | Calls |
| :--- | :--- | :--- |
| `set_started()` | `STARTED` | `on_started` |
| `set_alive()` | `ALIVE` | `on_alive` |
| `set_ready()` | `READY` | `on_ready` |
| `set_stopping()` | `STOPPING` | `on_stopping` |
| `set_error(err)` | `ERROR` | `on_error` |

`unbind()` stops the answers of this object.

## ProcessState

`ProcessState` is an `IntEnum`, so `state >= ProcessState.ALIVE` is true for `ALIVE` and `READY`.

| Value | Name |
| :--- | :--- |
| `0` | `NOT_STARTED` |
| `1` | `STARTED` |
| `2` | `ERROR` |
| `3` | `STOPPING` |
| `4` | `ALIVE` |
| `5` | `READY` |

## RuntimeRequirements

A skill declares what it needs before it loads and while it runs. It overrides the `runtime_requirements` class property of the `ovos-workshop` skill class.

```python
from ovos_utils.decorators import classproperty
from ovos_utils.process_utils import RuntimeRequirements
from ovos_workshop.skills.ovos import OVOSSkill

class MySkill(OVOSSkill):
    @classproperty
    def runtime_requirements(self):
        return RuntimeRequirements(network_before_load=False,
                                   internet_before_load=False,
                                   requires_internet=False,
                                   requires_network=False)
```

| Field | Default | Meaning |
| :--- | :--- | :--- |
| `network_before_load` | `True` | Wait for the network before the load |
| `internet_before_load` | `True` | Wait for the internet before the load |
| `gui_before_load` | `False` | Wait for a GUI before the load |
| `requires_internet` | `True` | Needs the internet to answer |
| `requires_network` | `True` | Needs the network to answer |
| `requires_gui` | `False` | Needs a GUI to answer |
| `no_internet_fallback` | `False` | Has a fallback for when the internet is away |
| `no_network_fallback` | `False` | Has a fallback for when the network is away |
| `no_gui_fallback` | `True` | Works by voice with no GUI |

## PIDLock

`PIDLock(service)` keeps one process for each service name.

```python
from ovos_utils.process_utils import PIDLock

lock = PIDLock("skills")
```

The file is `skills.pid` in the folder `mycroft` of the system temp directory. With `ovos-config`, the folder name is the config base folder. When the file exists, `PIDLock` sends `SIGKILL` to the process that it names. Then it writes the current PID. On `SIGINT` or `SIGTERM`, it deletes the file.

## Signal and reset_sigint_handler

`Signal(sig_value, func)` calls `func()` on a signal, then the handler that was there before. When that handler is the default, the chain raises `KeyboardInterrupt`. When the object is deleted, it puts the old handler back.

`reset_sigint_handler()` sets `SIGINT` to the default Python handler.

## MonotonicEvent

`MonotonicEvent` is a `threading.Event` whose timeout uses `time.monotonic`. A change of the system clock does not change the wait.

```python
from ovos_utils.process_utils import MonotonicEvent

event = MonotonicEvent()
is_set = event.wait(timeout=5.0)
```

---
[← ovos-logs](ovos-logs.md) · [Home](index.md) · [Next →](service-installer.md)
