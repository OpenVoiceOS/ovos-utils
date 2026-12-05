import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest import mock
from ovos_bus_client import MessageBusClient
from ovos_bus_client.message import Message
from ovos_utils.events import EventContainer
from ovos_utils.fakebus import AsyncFakeBus, FakeBus


def example_handler(message):
    pass


class TestEventContainer(unittest.TestCase):
    def test_init(self):
        bus = mock.MagicMock()

        # Set bus via init
        container = EventContainer(bus)
        self.assertEqual(container.bus, bus)

        # Set bus using .set_bus
        container = EventContainer(None)
        self.assertIsNotNone(container.bus)
        container.set_bus(bus)
        self.assertEqual(container.bus, bus)

    def test_add(self):
        bus = mock.MagicMock()
        container = EventContainer(bus)
        self.assertEqual(len(container.events), 0)

        # Test add normal event handler
        container.add('test1', example_handler)
        self.assertTrue(bus.on.called)

        # Test add single shot event handler
        len_before = len(container.events)
        container.add('test2', example_handler, once=True)
        self.assertEqual(len_before + 1, len(container.events))
        self.assertTrue(bus.once.called)

        # Verify correct content in event container
        self.assertTrue(('test1', example_handler) in container.events)
        self.assertEqual(len(container.events), 2)

    def test_remove(self):
        bus = mock.MagicMock()
        container = EventContainer(bus)
        self.assertEqual(len(container.events), 0)

        container.add('test1', example_handler)
        container.add('test2', example_handler)
        container.add('test3', example_handler)
        self.assertEqual(len(container.events), 3)

        self.assertTrue(('test2', example_handler) in container.events)
        container.remove('test2')
        self.assertTrue(('test2', example_handler) not in container.events)
        bus.remove.assert_called_once_with('test2', example_handler)
        bus.remove_all_listeners.assert_not_called()

    def test_clear(self):
        bus = mock.MagicMock()
        container = EventContainer(bus)

        container.add('test1', example_handler)
        container.add('test2', example_handler)
        container.add('test3', example_handler)
        self.assertEqual(len(container.events), 3)

        container.clear()
        self.assertEqual(len(container.events), 0)


class _ScopedRemovalMixin:
    """Removing from one container leaves every other listener in place."""

    def make_bus(self):
        raise NotImplementedError

    def fire(self, bus, name):
        raise NotImplementedError

    def setUp(self):
        self.bus = self.make_bus()
        self.calls = []

    def handler(self, tag):
        return lambda message: self.calls.append(tag)

    def test_other_container_keeps_its_handler(self):
        c1, c2 = EventContainer(self.bus), EventContainer(self.bus)
        c1.add("topic", self.handler("c1"))
        c2.add("topic", self.handler("c2"))
        self.assertTrue(c1.remove("topic"))
        self.fire(self.bus, "topic")
        self.assertEqual(self.calls, ["c2"])

    def test_other_container_keeps_its_once_handler(self):
        c1, c2 = EventContainer(self.bus), EventContainer(self.bus)
        c1.add("topic", self.handler("c1"), once=True)
        c2.add("topic", self.handler("c2"), once=True)
        self.assertTrue(c1.remove("topic"))
        self.fire(self.bus, "topic")
        self.assertEqual(self.calls, ["c2"])

    def test_direct_bus_handler_survives(self):
        container = EventContainer(self.bus)
        container.add("topic", self.handler("container"))
        self.bus.on("topic", self.handler("direct"))
        self.assertTrue(container.remove("topic"))
        self.fire(self.bus, "topic")
        self.assertEqual(self.calls, ["direct"])

    def test_clear_is_scoped(self):
        c1, c2 = EventContainer(self.bus), EventContainer(self.bus)
        c1.add("topic", self.handler("c1"))
        c2.add("topic", self.handler("c2"))
        c1.clear()
        self.fire(self.bus, "topic")
        self.assertEqual(self.calls, ["c2"])

    def leak_check(self, first, second):
        container = EventContainer(self.bus)
        handler = self.handler("h")
        container.add(first, handler)
        container.add(second, handler)
        self.assertTrue(container.remove("plain.topic"))
        self.fire(self.bus, "plain.topic")
        self.assertEqual(self.calls, [])
        self.fire(self.bus, "recognizer_loop:utterance")
        self.assertEqual(self.calls, ["h"])
        self.assertTrue(container.remove("recognizer_loop:utterance"))
        self.fire(self.bus, "recognizer_loop:utterance")
        self.assertEqual(self.calls, ["h"])

    def test_one_handler_on_migrated_then_plain_topic(self):
        self.leak_check("recognizer_loop:utterance", "plain.topic")

    def test_one_handler_on_plain_then_migrated_topic(self):
        self.leak_check("plain.topic", "recognizer_loop:utterance")

    def test_unregistered_topic_returns_false(self):
        self.assertFalse(EventContainer(self.bus).remove("topic"))

    def test_once_handler_can_add_itself_again(self):
        container = EventContainer(self.bus)
        other = EventContainer(self.bus)
        other.add("topic", self.handler("other"))

        def reschedule(message):
            self.calls.append("again")
            if self.calls.count("again") < 2:
                container.add("topic", reschedule, once=True)

        container.add("topic", reschedule, once=True)
        self.fire(self.bus, "topic")
        self.fire(self.bus, "topic")
        self.fire(self.bus, "topic")
        self.assertEqual(self.calls.count("again"), 2)
        self.assertEqual(self.calls.count("other"), 3)
        self.assertEqual(container.events, [])


class TestScopedRemovalFakeBus(_ScopedRemovalMixin, unittest.TestCase):
    def make_bus(self):
        return FakeBus()

    def fire(self, bus, name):
        bus.ee.emit(name, Message(name))


class TestScopedRemovalAsyncFakeBus(TestScopedRemovalFakeBus):
    def make_bus(self):
        return AsyncFakeBus()


class TestScopedRemovalMessageBusClient(_ScopedRemovalMixin, unittest.TestCase):
    """MessageBusClient registers and removes listeners without a connection."""

    def make_bus(self):
        return MessageBusClient()

    def fire(self, bus, name):
        # the client emitter runs handlers on a thread pool
        bus.emitter.emit(name, Message(name))
        bus.emitter._executor.shutdown(wait=True)
        bus.emitter._executor = ThreadPoolExecutor()

    # ovos-bus-client MessageBusClient.remove dedup fall-through: a handler
    # registered on a migrated topic and a plain topic keeps its plain-topic
    # listener when removed from the plain topic.
    @unittest.expectedFailure
    def test_one_handler_on_migrated_then_plain_topic(self):
        super().test_one_handler_on_migrated_then_plain_topic()

    @unittest.expectedFailure
    def test_one_handler_on_plain_then_migrated_topic(self):
        super().test_one_handler_on_plain_then_migrated_topic()
