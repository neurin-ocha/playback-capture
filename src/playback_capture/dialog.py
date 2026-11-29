"""The standard Windows save window (comdlg32), asked on a double-click."""

import ctypes
from ctypes import wintypes
from pathlib import Path
from typing import ClassVar

OFN_HIDEREADONLY = 0x4
OFN_NOCHANGEDIR = 0x8
OFN_PATHMUSTEXIST = 0x800
OFN_EXPLORER = 0x80000
NAME_CHARS = 32768
FILTER = "FLAC (*.flac)\0*.flac\0\0"


class OPENFILENAMEW(ctypes.Structure):
    _fields_: ClassVar[list] = [
        ("lStructSize", wintypes.DWORD),
        ("hwndOwner", wintypes.HWND),
        ("hInstance", wintypes.HINSTANCE),
        ("lpstrFilter", wintypes.LPCWSTR),
        ("lpstrCustomFilter", wintypes.LPWSTR),
        ("nMaxCustFilter", wintypes.DWORD),
        ("nFilterIndex", wintypes.DWORD),
        ("lpstrFile", wintypes.LPWSTR),
        ("nMaxFile", wintypes.DWORD),
        ("lpstrFileTitle", wintypes.LPWSTR),
        ("nMaxFileTitle", wintypes.DWORD),
        ("lpstrInitialDir", wintypes.LPCWSTR),
        ("lpstrTitle", wintypes.LPCWSTR),
        ("Flags", wintypes.DWORD),
        ("nFileOffset", wintypes.WORD),
        ("nFileExtension", wintypes.WORD),
        ("lpstrDefExt", wintypes.LPCWSTR),
        ("lCustData", wintypes.LPARAM),
        ("lpfnHook", ctypes.c_void_p),
        ("lpTemplateName", wintypes.LPCWSTR),
        ("pvReserved", ctypes.c_void_p),
        ("dwReserved", wintypes.DWORD),
        ("FlagsEx", wintypes.DWORD),
    ]


def save_dialog(start: Path, title: str) -> Path | None:
    """The file name chosen in the save window, which opens in `start`'s folder with its name
    filled in; None when the window is cancelled. No overwrite question: the recording never
    replaces a file, it takes the next free name."""
    comdlg32 = ctypes.WinDLL("comdlg32")
    kernel32 = ctypes.WinDLL("kernel32")
    kernel32.GetConsoleWindow.restype = wintypes.HWND
    name = ctypes.create_unicode_buffer(str(start.name), NAME_CHARS)
    # The filter holds NUL separators, which a plain c_wchar_p would cut at the first one.
    kinds = (ctypes.c_wchar * len(FILTER))(*FILTER)
    box = OPENFILENAMEW()
    box.lStructSize = ctypes.sizeof(box)
    box.hwndOwner = kernel32.GetConsoleWindow()
    box.lpstrFilter = ctypes.cast(kinds, wintypes.LPCWSTR)
    box.nFilterIndex = 1
    box.lpstrFile = ctypes.cast(name, wintypes.LPWSTR)
    box.nMaxFile = NAME_CHARS
    box.lpstrInitialDir = str(start.parent)
    box.lpstrTitle = title
    box.lpstrDefExt = "flac"
    box.Flags = OFN_EXPLORER | OFN_PATHMUSTEXIST | OFN_NOCHANGEDIR | OFN_HIDEREADONLY
    if comdlg32.GetSaveFileNameW(ctypes.byref(box)):
        return Path(name.value)
    if error := comdlg32.CommDlgExtendedError():
        raise OSError(f"the save window failed (CommDlgExtendedError 0x{error:04X})")
    return None
