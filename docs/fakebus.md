# FakeBus
<!-- agent-hint
covers: how to test bus code without a messagebus server, with FakeBus and AsyncFakeBus
source: ovos_utils/fakebus.py
generated: no
verify: python3 docs/check_examples.py
see: events.md
-->

`ovos_utils.fakebus` gives an in-process message bus and the message class. Use it to test bus code with no messagebus server. It copies the delivery rules of `MessageBusClient` and opens no websocket.

## FakeBus

```python
from ovos_utils.fakebus import FakeBus, FakeMessage

bus = FakeBus()

def on_utterance(message):
    print(message.data["utterances"])

bus.on("recognizer_loop:utterance", on_utterance)
bus.emit(FakeMessage("recognizer_loop:utterance", {"utterances": ["hello"]}))
```

`emit()` does these steps in this order:

1. It adds `context["session"]` when the message has none.
2. It serializes the message. A topic that is not valid raises `MalformedMessage`. A valid topic is one or more groups of ASCII letters, digits, `_` or `-`. A single `.` or `:` joins the groups.
3. It calls `on_message()`, which reads the session of the message.
4. It gives the serialized string to the `"message"` handlers.
5. It gives the message object to the handlers of the topic.
6. It gives a copy to the handlers of the bridged topics.

`emit()` logs an exception from a topic handler and does not raise it.

| Method | Does |
| :--- | :--- |
| `on(msg_type, handler)` | Adds a handler. The same topic and handler twice give one handler. |
| `once(msg_type, handler)` | Adds a handler that runs one time |
| `emit(message)` | Delivers a message in this process |
| `remove(msg_type, handler)` | Removes one handler |
| `remove_all_listeners(event_name)` | Removes all handlers of a topic |
| `wait_for_message(message_type, timeout)` | Waits for a message of that type |
| `wait_for_response(message, reply_type, timeout)` | Emits a message and waits for the reply |
| `run_forever()` | Only sets `started_running` |
| `run_in_thread()` | Calls `run_forever()` |
| `close()` | Calls `on_close()` |
| `create_client()` | Returns the same bus |

The two wait methods return `None` after `timeout` seconds. The default is 3 seconds. The default `reply_type` is the message type plus `.response`.

## Topic bridges

Two bridges deliver one `emit()` on a second topic.

- **Namespace bridge.** A legacy topic and its `ovos.*` topic are one event, such as `recognizer_loop:utterance` and `ovos.utterance.handle`. The copy has the payload shape of its topic. `NamespaceTranslator` of `ovos-spec-tools` holds the topic pairs.
- **Intent topic bridge.** `<skill_id>:<intent_name>` and `<skill_id>:<intent_name>.intent` are one event.

Two switches control the bridges. The spec topic of a pair is the `ovos.*` topic, or the intent topic with no `.intent` suffix. `modernize` delivers a legacy topic on its spec topic too. `emit_legacy` delivers a spec topic on its legacy topic too.

A third pair goes in one direction only. `emit_legacy` delivers `<skill_id>:stop` on `<skill_id>.stop`, and `<skill_id>.stop` has no copy. The intent topic bridge does not apply to the reserved names `converse`, `response`, `stop`, `fallback` and `common_query`.

Each switch is a keyword argument of `FakeBus`. With no argument, `FakeBus` reads `OVOS_BUS_MODERNIZE` or `OVOS_BUS_EMIT_LEGACY`. With no variable, it reads `websocket.modernize` or `websocket.emit_legacy` through `ovos-config`. The default is on.

Know these limits before you write a test:

- One handler that you add on both topics of a pair runs one time when the guard drops the copy. The guard drops a copy with the same payload and context that arrives less than 1 second after the original.
- When threads deliver messages to the same guard, it checks and records each message under a lock. This requires `ovos-spec-tools>=1.18.2a1`.
- It runs two times when the payload changes shape, such as `detach_intent` and `ovos.intent.deregister`. A first call of 1 second or more, or a handler that changes the message in place, has the same result.
- It runs two times for a `<skill_id>:stop` event, because `<skill_id>.stop` has no guard.
- All handlers of the two intent topics share one guard. When both topics have handlers and the guard drops the copy, only the handlers of the emitted topic run.
- A copy does not run the `"message"` handlers. Listen on the spec topic when the copy matters.
- One `FakeBus` is one bus connection. A test observer on it shares the guard of the code under test.

## Sessions

With `ovos-bus-client` installed, `emit()` writes the session of the bus into `context["session"]`. Without it, the context gets only the session ID, `default` unless you give a `session`.

These rules apply with `ovos-bus-client` installed:

- `on_message()` updates `SessionManager` for a named session only. It does not change the default session.
- An `ovos.session.update_default` message updates the session in `data["session_data"]`.
- A message with a malformed session does not reach its handlers. The bus emits `ovos.session.rejected` in its place.

## AsyncFakeBus

`AsyncFakeBus` stands in for the asyncio bus client.

```python
import asyncio
from ovos_utils.fakebus import AsyncFakeBus, FakeMessage

async def main():
    bus = AsyncFakeBus()
    received = []
    bus.on("test.ping", received.append)
    await bus.emit(FakeMessage("test.ping", {"n": 1}))
    print(received[0].data)  # {'n': 1}
    await bus.close()

asyncio.run(main())
```

Handler registration is synchronous, and the input and output methods are coroutines. Register a plain function, not an `async def` function.

| Synchronous | Coroutine |
| :--- | :--- |
| `on(msg_type, handler)` | `connect()` |
| `once(msg_type, handler)` | `close()` |
| `remove(msg_type, handler)` | `emit(message)` |
| `remove_all_listeners(event_name)` | `wait_for_message(message_type, timeout)` |
| `create_client()` | `wait_for_response(message, reply_type, timeout)` |

The session rules and the topic bridges are the same as in `FakeBus`.

## FakeMessage

`FakeMessage` is the `Message` class of `ovos-spec-tools`. `ovos_bus_client.Message` is the same class.

```python
from ovos_utils.fakebus import FakeMessage

message = FakeMessage("skill.action", {"key": "value"}, {"source": "test"})
reply = message.reply("skill.action.done")
```

| Method | Does |
| :--- | :--- |
| `serialize()` | Returns the message as a JSON string |
| `FakeMessage.deserialize(value)` | Builds a message from a JSON string or a dictionary |
| `forward(msg_type, data)` | Returns another message with the same context |
| `reply(msg_type, data, context)` | Returns another message and swaps `source` and `destination` |
| `response(data, context)` | Replies on the message type plus `.response` |
| `publish(msg_type, data, context)` | Deprecated. Use `forward()` or `reply()`. |

`ovos_utils.fakebus.Message` is a deprecated alias. `dig_for_message()` calls the function of `ovos-bus-client`, and returns `None` without that package.

---
[← Modules](modules.md) · [Home](index.md) · [Next →](events.md)
