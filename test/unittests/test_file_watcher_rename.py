"""A watched file that another file is renamed onto counts as changed."""
import os
from threading import Event
from unittest.mock import Mock

import pytest
from watchdog.events import FileMovedEvent

from ovos_utils.file_utils import FileEventHandler, FileWatcher


@pytest.mark.parametrize("exists", [True, False])
@pytest.mark.parametrize("ignore_creation", [True, False])
def test_rename_onto_the_watched_file(tmp_path, exists, ignore_creation):
    watched = tmp_path / "mycroft.conf"
    if exists:
        watched.write_text("old")
    called = Event()
    seen = []

    def on_change(path):
        seen.append((path, watched.read_text()))
        called.set()

    watcher = FileWatcher([str(watched)], on_change,
                          ignore_creation=ignore_creation)
    try:
        temporary = tmp_path / "mycroft.conf.tmp"
        temporary.write_text("new")
        os.replace(temporary, watched)
        assert called.wait(3)
    finally:
        watcher.shutdown()
    assert seen == [(str(watched), "new")]


def test_other_renames_are_ignored(tmp_path):
    watched, other = str(tmp_path / "watched"), str(tmp_path / "other")
    callback = Mock()
    handler = FileEventHandler(watched, callback)
    handler.on_any_event(FileMovedEvent(watched, other))
    handler.on_any_event(FileMovedEvent(str(tmp_path / "third"), other))
    callback.assert_not_called()


def test_an_error_of_the_callback_does_not_stop_the_handler(tmp_path):
    watched, other = str(tmp_path / "watched"), str(tmp_path / "other")
    callback = Mock(side_effect=RuntimeError)
    handler = FileEventHandler(watched, callback)
    handler.on_any_event(FileMovedEvent(other, watched))
    handler.on_any_event(FileMovedEvent(other, watched))
    assert callback.call_count == 2
