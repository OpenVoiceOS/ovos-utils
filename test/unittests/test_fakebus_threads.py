"""FakeBus registry bookkeeping must survive concurrent registration."""
import asyncio
import threading
import time

import pytest

from ovos_utils.fakebus import AsyncFakeBus, FakeBus, Message

pytestmark = pytest.mark.filterwarnings(
    "ignore:ovos_utils.fakebus.Message is deprecated:DeprecationWarning"
)

DURATION = 3.0


@pytest.mark.parametrize("bus_class", [FakeBus, AsyncFakeBus],
                         ids=["sync", "async"])
def test_registry_survives_concurrent_threads(bus_class):
    bus = bus_class()
    errors = []
    deadline = time.monotonic() + DURATION

    def noop(message=None):
        pass

    def run(work):
        def target():
            try:
                while time.monotonic() < deadline:
                    work()
            except BaseException as e:  # collect everything the caller would see
                errors.append(repr(e))
        return threading.Thread(target=target)

    def emit_pair():
        for t in ("speak", "skill-x:foo", "skill-x:foo.intent"):
            result = bus.emit(Message(t, {}))
            if asyncio.iscoroutine(result):
                asyncio.run(result)

    def churn_once():
        for t in ("speak", "skill-x:foo", "skill-x:foo.intent"):
            bus.on(t, noop)
            bus.once(t, noop2)
            bus.remove_all_listeners(t)

    def noop2(message=None):
        pass

    def churn_remove():
        for t in ("speak", "skill-x:foo", "skill-x:foo.intent"):
            bus.on(t, noop)
            bus.remove(t, noop)

    threads = [run(emit_pair), run(emit_pair), run(churn_once), run(churn_remove)]
    for th in threads:
        th.start()
    for th in threads:
        th.join()
    assert errors == []
