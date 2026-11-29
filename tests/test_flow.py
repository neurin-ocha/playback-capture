import re
import sys

import pytest

from playback_capture import __main__ as entry
from playback_capture import recorder
from playback_capture.cli import parse
from playback_capture.text import TEXT


def test_a_double_click_asks_where_to_save():
    assert entry.asks_where(parse([]), alone=True)


def test_a_dropped_file_or_folder_a_terminal_and_a_list_are_not_asked():
    assert not entry.asks_where(parse(["some folder"]), alone=True)
    assert not entry.asks_where(parse([]), alone=False)
    assert not entry.asks_where(parse(["--list"]), alone=True)


def test_the_save_window_starts_at_a_dated_name_and_cancel_ends_without_recording(
    monkeypatch, tmp_path
):
    folder = tmp_path / "playback-capture"
    asked = []

    def cancel(start, title):
        asked.append((start, title))

    def must_not(*args, **kwargs):
        raise AssertionError("called after the save window was cancelled")

    monkeypatch.setattr(sys, "argv", ["playback-capture", "--lang", "en"])
    monkeypatch.setattr(entry, "own_window", lambda: True)
    monkeypatch.setattr(entry, "save_dialog", cancel)
    monkeypatch.setattr(entry, "default_target", lambda: folder)
    monkeypatch.setattr(entry.msvcrt, "getwch", must_not)
    monkeypatch.setattr(recorder, "record", must_not)
    with pytest.raises(SystemExit) as end:
        entry.main()
    assert end.value.code == 0
    [(start, title)] = asked
    assert start.parent == folder
    assert re.fullmatch(r"recording-\d{8}-\d{6}\.flac", start.name)
    assert title == TEXT["en"]["dialog"]
    assert list(folder.iterdir()) == []
