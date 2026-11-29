import ctypes

from playback_capture.dialog import OPENFILENAMEW


def test_the_save_window_struct_matches_the_windows_header():
    assert ctypes.sizeof(OPENFILENAMEW) == (152 if ctypes.sizeof(ctypes.c_void_p) == 8 else 88)
    assert OPENFILENAMEW.lpstrFile.offset == (48 if ctypes.sizeof(ctypes.c_void_p) == 8 else 28)
