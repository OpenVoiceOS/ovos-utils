# Events
<!-- agent-hint
covers: how to track bus handlers with EventContainer, wrap handlers and schedule events
source: ovos_utils/events.py
generated: no
verify: python3 docs/check_examples.py
see: log.md
-->

`ovos_utils.events` tracks the bus handlers of a skill or plugin, so that you can remove them at shutdown.

## EventContainer

```python
from ovos_utils.events import EventContainer
from ovos_utils.fakebus import FakeBus, FakeMessage

bus = FakeBus()
container = EventContainer(bus)

def handler(message):
    print(message.msg_type)

container.add("my.event", handler)
container.add("my.first.event", handler, once=True)
bus.emit(FakeMessage("my.event"))  # prints my.event
container.clear()
```

With no bus, `EventContainer()` makes a `FakeBus`.

| Method | Does |
| :--- | :--- |
| `set_bus(bus)` | Sets the message bus |
| `add(name, handler, once=False)` | Adds a handler. With `once=True`, it runs one time. |
| `remove(name)` | Removes the handlers that this container added for `name`. Returns `True` when it found one. |
| `clear()` | Removes all handlers of this container |
| `__iter__` | Gives the `(name, handler)` pairs |

`remove()` and `clear()` keep the handlers that other code added to the bus.

## Handler wrappers

`create_wrapper(handler, skill_id, on_start, on_end, on_error)` returns a function for an intent handler. That function does these steps:

1. It removes the skill ID prefix from the keys of `message.data`.
2. It calls `on_start(message)`.
3. It calls `handler(message)`, or `handler()` when the handler takes no argument.
4. On an exception, it calls `on_error(e, message)`, or `on_error(e)`.
5. It calls `on_end(message)`, also after an exception.

`create_basic_wrapper(handler, on_error)` calls the handler and logs an exception. Then it calls `on_error(e)`.

`unmunge_message(message, skill_id)` does step 1 alone. The prefix is the skill ID with `_` for each character that is not a letter or a digit. For the skill `my.skill`, the key `my_skillPlace` becomes `Place`.

`get_handler_name(handler)` returns the function name. When the owner of a method has a `name`, the result is `name.function`.

## EventSchedulerInterface

This class is deprecated. Import it from `ovos-bus-client`:

```python
from ovos_bus_client.apis.events import EventSchedulerInterface
```

The class in `ovos_utils.events` emits the `mycroft.scheduler.*` messages.

| Method | Does |
| :--- | :--- |
| `set_bus(bus)` | Sets the message bus |
| `set_id(skill_id)` | Sets the skill ID, which prefixes each event name |
| `schedule_event(handler, when, data, name, context)` | Schedules one event |
| `schedule_repeating_event(handler, when, interval, data, name, context)` | Schedules a repeating event |
| `update_scheduled_event(name, data)` | Changes the data of an event |
| `cancel_scheduled_event(name)` | Cancels an event |
| `get_scheduled_event_status(name)` | Returns the seconds until the event. Raises an exception with no answer. |
| `cancel_all_repeating_events()` | Cancels all repeating events |
| `shutdown()` | Cancels the repeating events and removes the handlers |

`when` is a `datetime`, or a delay in seconds that is zero or more. A `datetime` with no time zone gets the configured time zone.

---
[← FakeBus](fakebus.md) · [Home](index.md) · [Next →](log.md)
