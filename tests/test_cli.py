import os
import re
import string
import sys
from pathlib import Path

import pytest

from playback_capture import __main__ as entry
from playback_capture.cli import own_window, parse
from playback_capture.text import TEXT, Say


def test_no_arguments_records_the_first_program_with_sound_to_the_default_folder():
    args = parse([])
    assert args.target is None and args.app is None and args.pid is None and not args.all
    assert (args.silence, args.max, args.wait) == (5.0, 20.0, 10.0)
    assert args.gap_stop is None and args.length is None and not args.wav


def test_a_dropped_path_is_the_target():
    assert parse([r"some folder\song one.flac"]).target == Path("some folder", "song one.flac")


def test_choices_of_what_to_record():
    assert parse(["--app", "vlc"]).app == "vlc"
    assert parse(["--pid", "1234"]).pid == 1234
    assert parse(["--all"]).all


@pytest.mark.parametrize("argv", [["--app", "a", "--pid", "1"], ["--all", "--app", "a"]])
def test_only_one_choice_of_what_to_record(argv):
    with pytest.raises(SystemExit):
        parse(argv)


def test_gap_stop_is_off_unless_asked_and_has_a_default_length():
    assert parse(["--gap-stop"]).gap_stop == 0.25
    assert parse(["--gap-stop", "0.5"]).gap_stop == 0.5


@pytest.mark.parametrize("option", ["--silence", "--max", "--wait", "--length", "--gap-stop"])
def test_times_must_be_positive(option):
    with pytest.raises(SystemExit):
        parse([option, "0"])


def test_lang_is_given_or_taken_from_the_system():
    assert parse(["--lang", "ko"]).lang == "ko"
    assert parse([]).lang in TEXT


def test_version_prints_the_package_version(capsys):
    with pytest.raises(SystemExit):
        parse(["--version"])
    assert re.fullmatch(r"playback-capture \S+\n", capsys.readouterr().out)


def test_every_message_exists_in_both_languages_with_the_same_fields():
    fields = {
        lang: {k: {f for _, f, _, _ in string.Formatter().parse(v) if f} for k, v in words.items()}
        for lang, words in TEXT.items()
    }
    assert fields["en"] == fields["ko"]
    assert Say("ko")("saved", path="x") == "저장: x"


def test_a_test_run_does_not_own_its_console():
    assert not own_window()


def test_korean_text_through_a_cp1252_pipe_ends_normally(monkeypatch):
    read_end, write_end = os.pipe()
    monkeypatch.setattr(sys, "argv", ["playback-capture", "--list", "--lang", "ko"])
    monkeypatch.setattr(entry, "run", lambda args, ask: Say(args.lang).out("list_head"))
    with open(write_end, "w", encoding="cp1252") as pipe:
        monkeypatch.setattr(sys, "stdout", pipe)
        monkeypatch.setattr(sys, "stderr", pipe)
        with pytest.raises(SystemExit) as end:
            entry.main()
    with open(read_end, "rb") as got:
        text = got.read().decode("utf-8")
    assert end.value.code == 0
    assert text.strip() == TEXT["ko"]["list_head"]
