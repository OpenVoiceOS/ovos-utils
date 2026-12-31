import pytest

from ovos_utils.fakebus import FakeBus, Message
from ovos_utils.process_utils import ProcessStatus


@pytest.mark.parametrize("query", ["skills.x.is_alive", "skills.x.is_ready", "mycroft.x.all_loaded"])
def test_unbind_leaves_only_the_other_instance_answering(query):
    bus = FakeBus()
    old = ProcessStatus("x", bus, namespace="skills")
    old.set_stopping()
    new = ProcessStatus("x", bus, namespace="skills")
    new.set_ready()
    answers = []
    bus.on(f"{query}.response", lambda message: answers.append(message.data["status"]))

    old.unbind()
    old.unbind()
    bus.emit(Message(query))

    assert answers == [True]
