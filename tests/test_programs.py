from playback_capture.programs import exe_name, roots_named, roots_of

PROCS = {
    4: (0, "System"),
    900: (4, "explorer.exe"),
    1000: (900, "chrome.exe"),
    1010: (1000, "chrome.exe"),
    1020: (1000, "chrome.exe"),
    1021: (1020, "chrome.exe"),
    2000: (900, "Player.exe"),
    2100: (2000, "renderer.exe"),
    3000: (900, "vlc.exe"),
    3100: (900, "vlc.exe"),
}


def test_names_match_with_or_without_exe_and_in_any_case():
    assert exe_name("firefox") == exe_name("Firefox.EXE") == "firefox.exe"


def test_a_program_is_captured_at_its_topmost_process_of_the_same_name():
    assert roots_named("chrome", PROCS) == {1000: "chrome.exe"}
    assert roots_named("player", PROCS) == {2000: "Player.exe"}


def test_two_separate_copies_are_two_roots():
    assert roots_named("vlc", PROCS) == {3000: "vlc.exe", 3100: "vlc.exe"}


def test_a_session_in_a_child_maps_to_the_root_and_gone_pids_are_left_out():
    assert roots_of([1021, 1010, 2100, 4242], PROCS) == {1000: "chrome.exe", 2100: "renderer.exe"}


def test_a_parent_loop_ends():
    assert set(roots_named("a", {1: (2, "a.exe"), 2: (1, "a.exe")})) <= {1, 2}
