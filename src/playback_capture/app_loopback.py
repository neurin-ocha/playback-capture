"""Capture the sound of one process tree (application loopback, Windows 10 2004 or later).

Follows Microsoft's ApplicationLoopback sample: ActivateAudioInterfaceAsync on the virtual
process-loopback device, then a shared-mode IAudioClient in an explicit float32 format,
because GetMixFormat is not implemented on that device.
"""

import ctypes
import queue
import threading
from ctypes import POINTER, Structure, byref, c_int, c_long, c_uint64, c_void_p, wintypes
from typing import ClassVar

import comtypes
import numpy as np
from comtypes import COMMETHOD, GUID, COMObject, IUnknown
from pycaw.api.audioclient import WAVEFORMATEX, IAudioClient
from pycaw.utils import AudioUtilities

VIRTUAL_AUDIO_DEVICE_PROCESS_LOOPBACK = "VAD\\Process_Loopback"
AUDIOCLIENT_ACTIVATION_TYPE_PROCESS_LOOPBACK = 1
PROCESS_LOOPBACK_MODE_INCLUDE_TARGET_PROCESS_TREE = 0
VT_BLOB = 65
AUDCLNT_SHAREMODE_SHARED = 0
AUDCLNT_STREAMFLAGS_LOOPBACK = 0x00020000
AUDCLNT_STREAMFLAGS_EVENTCALLBACK = 0x00040000
AUDCLNT_STREAMFLAGS_SRC_DEFAULT_QUALITY = 0x08000000
AUDCLNT_STREAMFLAGS_AUTOCONVERTPCM = 0x80000000
AUDCLNT_BUFFERFLAGS_SILENT = 0x2
WAVE_FORMAT_IEEE_FLOAT = 3
CLSCTX_ALL = 0x17
BUFFER_HNS = 2_000_000
ACTIVATE_TIMEOUT = 5.0

_kernel32 = ctypes.WinDLL("kernel32")
_kernel32.CreateEventW.argtypes = [c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR]
_kernel32.CreateEventW.restype = wintypes.HANDLE
_kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
_kernel32.WaitForSingleObject.restype = wintypes.DWORD
_kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
_kernel32.CloseHandle.restype = wintypes.BOOL


class AUDIOCLIENT_PROCESS_LOOPBACK_PARAMS(Structure):
    _fields_ = [("TargetProcessId", wintypes.DWORD), ("ProcessLoopbackMode", c_int)]


class AUDIOCLIENT_ACTIVATION_PARAMS(Structure):
    _fields_ = [
        ("ActivationType", c_int),
        ("ProcessLoopbackParams", AUDIOCLIENT_PROCESS_LOOPBACK_PARAMS),
    ]


class BLOB(Structure):
    _fields_ = [("cbSize", wintypes.ULONG), ("pBlobData", c_void_p)]


class PROPVARIANT(Structure):
    """Only the VT_BLOB arm of the union is needed here."""

    _fields_ = [
        ("vt", wintypes.USHORT),
        ("wReserved1", wintypes.WORD),
        ("wReserved2", wintypes.WORD),
        ("wReserved3", wintypes.WORD),
        ("blob", BLOB),
    ]


class IActivateAudioInterfaceAsyncOperation(IUnknown):
    _iid_ = GUID("{72A22D78-CDE4-431D-B8CC-843A71199B6D}")
    _methods_: ClassVar[list] = [
        COMMETHOD(
            [],
            ctypes.HRESULT,
            "GetActivateResult",
            (["out"], POINTER(c_long), "activateResult"),
            (["out"], POINTER(POINTER(IUnknown)), "activatedInterface"),
        )
    ]


class IActivateAudioInterfaceCompletionHandler(IUnknown):
    _iid_ = GUID("{41D949AB-9862-444A-80F6-C261334DA5EB}")
    _methods_: ClassVar[list] = [
        COMMETHOD(
            [],
            ctypes.HRESULT,
            "ActivateCompleted",
            (["in"], POINTER(IActivateAudioInterfaceAsyncOperation), "operation"),
        )
    ]


class IAgileObject(IUnknown):
    _iid_ = GUID("{94EA2B94-E9CC-49E0-C0FF-EE64CA8F5B90}")
    _methods_: ClassVar[list] = []


class IAudioCaptureClient(IUnknown):
    _iid_ = GUID("{C8ADBD64-E71E-48A0-A4DE-185C395CD317}")
    _methods_: ClassVar[list] = [
        COMMETHOD(
            [],
            ctypes.HRESULT,
            "GetBuffer",
            (["out"], POINTER(c_void_p), "ppData"),
            (["out"], POINTER(wintypes.UINT), "pNumFramesToRead"),
            (["out"], POINTER(wintypes.DWORD), "pdwFlags"),
            (["out"], POINTER(c_uint64), "pu64DevicePosition"),
            (["out"], POINTER(c_uint64), "pu64QPCPosition"),
        ),
        COMMETHOD([], ctypes.HRESULT, "ReleaseBuffer", (["in"], wintypes.UINT, "NumFramesRead")),
        COMMETHOD(
            [],
            ctypes.HRESULT,
            "GetNextPacketSize",
            (["out"], POINTER(wintypes.UINT), "pNumFramesInNextPacket"),
        ),
    ]


class _Completion(COMObject):
    """The activation calls back on a worker thread, so the handler must be agile."""

    _com_interfaces_: ClassVar[list] = [IActivateAudioInterfaceCompletionHandler, IAgileObject]

    def __init__(self) -> None:
        super().__init__()
        self.done = threading.Event()
        self.hr = 0
        self.unknown = None

    def ActivateCompleted(self, operation) -> int:
        try:
            self.hr, self.unknown = operation.GetActivateResult()
        finally:
            self.done.set()
        return 0


def activation_params(pid: int) -> AUDIOCLIENT_ACTIVATION_PARAMS:
    return AUDIOCLIENT_ACTIVATION_PARAMS(
        AUDIOCLIENT_ACTIVATION_TYPE_PROCESS_LOOPBACK,
        AUDIOCLIENT_PROCESS_LOOPBACK_PARAMS(pid, PROCESS_LOOPBACK_MODE_INCLUDE_TARGET_PROCESS_TREE),
    )


def float_format(rate: int, channels: int = 2) -> WAVEFORMATEX:
    align = channels * 4
    return WAVEFORMATEX(WAVE_FORMAT_IEEE_FLOAT, channels, rate, rate * align, align, 32, 0)


def mix_rate() -> int:
    """Sample rate of the default output device, which the captured stream is converted to."""
    unknown = AudioUtilities.GetSpeakers()._dev.Activate(IAudioClient._iid_, CLSCTX_ALL, None)
    fmt = unknown.QueryInterface(IAudioClient).GetMixFormat()
    try:
        return int(fmt.contents.nSamplesPerSec)
    finally:
        ctypes.windll.ole32.CoTaskMemFree(fmt)


def activate(pid: int) -> IAudioClient:
    """An IAudioClient for `pid` and its child processes. Call from an MTA thread."""
    activate_async = ctypes.WinDLL("mmdevapi").ActivateAudioInterfaceAsync
    activate_async.argtypes = [
        wintypes.LPCWSTR,
        POINTER(GUID),
        POINTER(PROPVARIANT),
        POINTER(IActivateAudioInterfaceCompletionHandler),
        POINTER(POINTER(IActivateAudioInterfaceAsyncOperation)),
    ]
    activate_async.restype = ctypes.HRESULT
    params = activation_params(pid)
    prop = PROPVARIANT(vt=VT_BLOB)
    prop.blob = BLOB(ctypes.sizeof(params), ctypes.cast(byref(params), c_void_p))
    handler = _Completion()
    operation = POINTER(IActivateAudioInterfaceAsyncOperation)()
    activate_async(
        VIRTUAL_AUDIO_DEVICE_PROCESS_LOOPBACK,
        byref(IAudioClient._iid_),
        byref(prop),
        handler.QueryInterface(IActivateAudioInterfaceCompletionHandler),
        byref(operation),
    )
    if not handler.done.wait(ACTIVATE_TIMEOUT):
        raise TimeoutError(f"process loopback activation for PID {pid} did not complete")
    if handler.hr < 0 or not handler.unknown:
        raise OSError(
            f"process loopback activation for PID {pid} failed: 0x{handler.hr & 0xFFFFFFFF:08X}"
        )
    return handler.unknown.QueryInterface(IAudioClient)


class AppLoopback:
    """Stream the sound of `pid` and its children as float32 blocks of `block_frames`.

    Blocks go to `out` as (key, block); an error in the capture thread arrives as (key, exc).
    """

    def __init__(
        self,
        pid: int,
        rate: int,
        block_frames: int,
        out: queue.Queue,
        key: object = None,
        channels: int = 2,
    ) -> None:
        self.pid, self.rate, self.channels = pid, rate, channels
        self._block_frames, self._out = block_frames, out
        self._key = pid if key is None else key
        self._stop = threading.Event()
        self._ready = threading.Event()
        self._error: BaseException | None = None
        self._thread = threading.Thread(target=self._run, name=f"app-loopback-{pid}", daemon=True)
        self._thread.start()
        self._ready.wait()
        if self._error is not None:
            raise self._error

    def close(self) -> None:
        self._stop.set()
        self._thread.join()

    def _run(self) -> None:
        comtypes.CoInitializeEx(comtypes.COINIT_MULTITHREADED)
        try:
            self._capture()
        finally:
            comtypes.CoUninitialize()

    def _capture(self) -> None:
        event = _kernel32.CreateEventW(None, False, False, None)
        try:
            try:
                client = activate(self.pid)
                fmt = float_format(self.rate, self.channels)
                client.Initialize(
                    AUDCLNT_SHAREMODE_SHARED,
                    AUDCLNT_STREAMFLAGS_LOOPBACK
                    | AUDCLNT_STREAMFLAGS_EVENTCALLBACK
                    | AUDCLNT_STREAMFLAGS_AUTOCONVERTPCM
                    | AUDCLNT_STREAMFLAGS_SRC_DEFAULT_QUALITY,
                    BUFFER_HNS,
                    0,
                    byref(fmt),
                    None,
                )
                client.SetEventHandle(event)
                unknown = client.GetService(byref(IAudioCaptureClient._iid_))
                capture = unknown.QueryInterface(IAudioCaptureClient)
                client.Start()
            except BaseException as exc:  # noqa: BLE001 - raised again in the opening thread
                self._error = exc
                return
            finally:
                self._ready.set()
            try:
                self._pump(capture, event)
            except BaseException as exc:  # noqa: BLE001 - handed to the reading thread as a block
                self._out.put((self._key, exc))
            finally:
                client.Stop()
        finally:
            _kernel32.CloseHandle(event)

    def _pump(self, capture, event) -> None:
        wait = _kernel32.WaitForSingleObject
        frame_bytes = 4 * self.channels
        pending: list[np.ndarray] = []
        have = 0
        while not self._stop.is_set():
            wait(event, 100)
            while capture.GetNextPacketSize() > 0:
                data, frames, flags, _, _ = capture.GetBuffer()
                if flags & AUDCLNT_BUFFERFLAGS_SILENT or not data:
                    chunk = np.zeros((frames, self.channels), np.float32)
                else:
                    raw = ctypes.string_at(data, frames * frame_bytes)
                    chunk = np.frombuffer(raw, np.float32).reshape(-1, self.channels)
                capture.ReleaseBuffer(frames)
                pending.append(chunk)
                have += frames
                while have >= self._block_frames:
                    joined = np.concatenate(pending)
                    self._out.put((self._key, joined[: self._block_frames]))
                    rest = joined[self._block_frames :]
                    pending, have = [rest], len(rest)
