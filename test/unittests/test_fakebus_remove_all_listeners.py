"""remove_all_listeners releases the dedup registry of FakeBus and AsyncFakeBus
exactly as MessageBusClient and AsyncMessageBusClient do."""
import asyncio

import pytest
from pyee import EventEmitter

from ovos_utils.fakebus import AsyncFakeBus, FakeBus, Message

pytestmark = pytest.mark.filterwarnings(
    "ignore:ovos_utils.fakebus.Message is deprecated:DeprecationWarning"
)

LEGACY = "speak"
SPEC = "ovos.utterance.speak"
PLAIN = "plain.topic"
INTENT = "myskill.foo:HelloIntent"
INTENT_LEGACY = "myskill.foo:HelloIntent.intent"


def _emit(bus, msg_type):
    result = bus.emit(Message(msg_type, {}))
    if asyncio.iscoroutine(result):
        asyncio.run(result)


def _sizes(bus):
    return (len(bus._dedup_registrations), len(bus._handler_guards),
            len(bus._intent_pair_guards))


def _counter():
    calls = []

    def handler(message=None):
        calls.append(message.msg_type)
    return handler, calls


@pytest.fixture(params=[FakeBus, AsyncFakeBus], ids=["sync", "async"])
def bus(request):
    return request.param()


def test_issue_reproduction_leaves_empty_registries(bus):
    def h(message):
        pass

    bus.on("recognizer_loop:utterance", h)
    bus.remove_all_listeners("recognizer_loop:utterance")
    assert (len(bus._dedup_registrations), len(bus._handler_guards)) == (0, 0)


def test_migrated_and_plain_topic_keep_plain_listener(bus):
    handler, calls = _counter()
    bus.on(LEGACY, handler)
    bus.on(PLAIN, handler)
    bus.remove_all_listeners(LEGACY)
    assert [ev for ev, _ in bus._dedup_registrations.get(handler, [])] == []
    assert _sizes(bus) == (0, 0, 0)
    _emit(bus, PLAIN)
    _emit(bus, LEGACY)
    assert calls == [PLAIN]


def test_two_handlers_on_one_migrated_topic(bus):
    h1, calls1 = _counter()
    h2, calls2 = _counter()
    bus.on(LEGACY, h1)
    bus.on(LEGACY, h2)
    bus.remove_all_listeners(LEGACY)
    assert _sizes(bus) == (0, 0, 0)
    _emit(bus, LEGACY)
    assert calls1 == calls2 == []


def test_other_spelling_registration_is_kept(bus):
    handler, calls = _counter()
    bus.on(LEGACY, handler)
    bus.on(SPEC, handler)
    bus.remove_all_listeners(LEGACY)
    assert [ev for ev, _ in bus._dedup_registrations[handler]] == [SPEC]
    assert list(bus._handler_guards) == [handler]
    _emit(bus, SPEC)
    assert calls == [SPEC]


@pytest.mark.parametrize("emitted", [LEGACY, SPEC])
def test_reregistered_handler_fires_once_per_message(bus, emitted):
    handler, calls = _counter()
    bus.on(LEGACY, handler)
    bus.on(SPEC, handler)
    bus.remove_all_listeners(LEGACY)
    bus.remove_all_listeners(SPEC)
    bus.on(LEGACY, handler)
    bus.on(SPEC, handler)
    _emit(bus, emitted)
    assert len(calls) == 1


def test_intent_pair_guard_released(bus):
    handler, calls = _counter()
    other, other_calls = _counter()
    bus.on(INTENT, handler)
    bus.on(INTENT_LEGACY, other)
    assert len(bus._intent_pair_guards) == 1
    bus.remove_all_listeners(INTENT)
    # the legacy spelling is still registered, so the pair guard stays
    assert len(bus._intent_pair_guards) == 1
    assert list(bus._dedup_registrations) == [other]
    bus.remove_all_listeners(INTENT_LEGACY)
    assert _sizes(bus) == (0, 0, 0)
    bus.on(INTENT, handler)
    _emit(bus, INTENT)
    assert calls == [INTENT]


def test_unknown_topic_is_a_no_op(bus):
    handler, calls = _counter()
    bus.on(LEGACY, handler)
    before = _sizes(bus)
    bus.remove_all_listeners("never.registered")
    assert _sizes(bus) == before
    _emit(bus, LEGACY)
    assert calls == [LEGACY]


def test_empty_bus_remove_all_listeners_is_a_no_op(bus):
    bus.remove_all_listeners("never.registered")
    assert _sizes(bus) == (0, 0, 0)


# parity with the real clients ------------------------------------------------

def _client(kind):
    from ovos_bus_client.client import MessageBusClient
    from ovos_bus_client.client.async_client import AsyncMessageBusClient
    if kind == "sync":
        return MessageBusClient(emitter=EventEmitter())
    return AsyncMessageBusClient()


def _seq_issue(bus, h):
    bus.on("recognizer_loop:utterance", h)
    return ["recognizer_loop:utterance"]


def _seq_migrated_and_plain(bus, h):
    bus.on(LEGACY, h)
    bus.on(PLAIN, h)
    return [LEGACY]


def _seq_both_spellings(bus, h):
    bus.on(LEGACY, h)
    bus.on(SPEC, h)
    return [LEGACY]


def _seq_two_topics_removed(bus, h):
    bus.on(LEGACY, h)
    bus.on(SPEC, h)
    return [LEGACY, SPEC]


def _seq_intent_pair(bus, h):
    bus.on(INTENT, h)
    bus.on(INTENT_LEGACY, h)
    return [INTENT]


def _seq_intent_pair_both(bus, h):
    bus.on(INTENT, h)
    bus.on(INTENT_LEGACY, h)
    return [INTENT, INTENT_LEGACY]


def _seq_once(bus, h):
    bus.once(LEGACY, h)
    return [LEGACY]


def _seq_unknown(bus, h):
    bus.on(PLAIN, h)
    return ["never.registered"]


SEQUENCES = [_seq_issue, _seq_migrated_and_plain, _seq_both_spellings,
             _seq_two_topics_removed, _seq_intent_pair,
             _seq_intent_pair_both, _seq_once, _seq_unknown]


def _snapshot(bus, topics):
    h_regs = sorted(ev for regs in bus._dedup_registrations.values()
                    for ev, _ in regs)
    emitter = bus.ee if isinstance(bus, (FakeBus, AsyncFakeBus)) else bus.emitter
    listeners = {t: len(emitter.listeners(t)) for t in topics}
    return (len(bus._dedup_registrations), len(bus._handler_guards),
            len(bus._intent_pair_guards), h_regs, listeners)


@pytest.mark.parametrize("kind", ["sync", "async"])
@pytest.mark.parametrize("seq", SEQUENCES, ids=lambda f: f.__name__[5:])
def test_parity_with_message_bus_client(kind, seq):
    fake = FakeBus() if kind == "sync" else AsyncFakeBus()
    real = _client(kind)
    all_topics = [LEGACY, SPEC, PLAIN, INTENT, INTENT_LEGACY,
                  "recognizer_loop:utterance", "never.registered"]
    snapshots = []
    for b in (fake, real):
        def h(message=None):
            pass
        for t in seq(b, h):
            b.remove_all_listeners(t)
        snapshots.append(_snapshot(b, all_topics))
    assert snapshots[0] == snapshots[1]
