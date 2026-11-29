import shutil
import sys

import numpy as np
import pytest

from playback_capture import __main__ as entry
from playback_capture import recorder, volume
from playback_capture.text import TEXT


def finish(monkeypatch, capsys, argv, alone=False):
    """Run the entry as the user would; returns the exit code and everything it printed."""
    monkeypatch.setattr(sys, "argv", ["playback-capture", "--lang", "ko", *argv])
    monkeypatch.setattr(entry, "own_window", lambda: alone)
    monkeypatch.setattr(entry.msvcrt, "getwch", lambda: "")
    with pytest.raises(SystemExit) as end:
        entry.main()
    out = capsys.readouterr()
    return end.value.code, out.out + out.err


def says_make_the_folder(text, folder):
    return "Traceback" not in text and TEXT["ko"]["no_folder"].format(path=folder) in text


def record_then(monkeypatch, after):
    """Stand-ins for the capture: one second of tone is recorded, then `after()` runs."""

    class Sources:
        rate = 48000

        def __init__(self, *args, **kwargs):
            pass

    def record(sources, watch, limits):
        after()
        return np.full((48000, 2), 0.5, np.float32), ""

    monkeypatch.setattr(recorder, "AppSources", Sources)
    monkeypatch.setattr(recorder, "record", record)
    monkeypatch.setattr(volume, "quiet_apps", list)


def test_a_file_in_a_missing_folder_asks_for_the_folder(monkeypatch, capsys, tmp_path):
    missing = tmp_path / "nope"
    code, text = finish(monkeypatch, capsys, [str(missing / "song.flac")])
    assert code == 1 and says_make_the_folder(text, missing)
    assert not missing.exists()


def test_a_named_folder_that_is_missing_is_not_made(monkeypatch, capsys, tmp_path):
    missing = tmp_path / "nope" / "deeper"
    code, text = finish(monkeypatch, capsys, [str(missing)])
    assert code == 1 and says_make_the_folder(text, missing)
    assert not (tmp_path / "nope").exists()


@pytest.mark.parametrize("alone", [False, True])
def test_a_default_folder_that_cannot_be_made_asks_for_it(monkeypatch, capsys, tmp_path, alone):
    (tmp_path / "Music").write_text("a file where the folder should be")
    folder = tmp_path / "Music" / "playback-capture"
    monkeypatch.setattr(entry, "default_target", lambda: folder)
    monkeypatch.setattr(entry, "save_dialog", lambda *a: pytest.fail("save window opened"))
    code, text = finish(monkeypatch, capsys, [], alone)
    assert code == 1 and says_make_the_folder(text, folder)


def test_a_folder_removed_while_recording_is_made_again_and_the_recording_kept(
    monkeypatch, capsys, tmp_path
):
    folder = tmp_path / "out"
    folder.mkdir()
    record_then(monkeypatch, lambda: shutil.rmtree(folder))
    code, text = finish(monkeypatch, capsys, [str(folder / "song.flac")])
    assert code == 0 and (folder / "song.flac").is_file()
    assert TEXT["ko"]["saved"].format(path=folder / "song.flac") in text


def test_a_folder_that_cannot_be_made_again_at_saving_asks_for_it(monkeypatch, capsys, tmp_path):
    folder = tmp_path / "out"
    folder.mkdir()

    def file_in_its_place():
        folder.rmdir()
        folder.write_text("a file where the folder was")

    record_then(monkeypatch, file_in_its_place)
    code, text = finish(monkeypatch, capsys, [str(folder / "song.flac")])
    assert code == 1 and says_make_the_folder(text, folder)
