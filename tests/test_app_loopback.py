import ctypes

from playback_capture.app_loopback import (
    AUDIOCLIENT_ACTIVATION_PARAMS,
    AUDIOCLIENT_ACTIVATION_TYPE_PROCESS_LOOPBACK,
    PROCESS_LOOPBACK_MODE_INCLUDE_TARGET_PROCESS_TREE,
    PROPVARIANT,
    activation_params,
    float_format,
)

POINTER_SIZE = ctypes.sizeof(ctypes.c_void_p)


def test_struct_sizes_match_the_windows_headers():
    assert ctypes.sizeof(AUDIOCLIENT_ACTIVATION_PARAMS) == 12
    assert ctypes.sizeof(PROPVARIANT) == (24 if POINTER_SIZE == 8 else 16)
    assert PROPVARIANT.blob.offset == 8


def test_activation_params_target_the_process_tree():
    p = activation_params(4321)
    assert p.ActivationType == AUDIOCLIENT_ACTIVATION_TYPE_PROCESS_LOOPBACK
    assert p.ProcessLoopbackParams.TargetProcessId == 4321
    assert p.ProcessLoopbackParams.ProcessLoopbackMode == (
        PROCESS_LOOPBACK_MODE_INCLUDE_TARGET_PROCESS_TREE
    )


def test_float_format_is_stereo_float32():
    f = float_format(48000)
    assert (f.wFormatTag, f.nChannels, f.nSamplesPerSec) == (3, 2, 48000)
    assert (f.wBitsPerSample, f.nBlockAlign, f.nAvgBytesPerSec, f.cbSize) == (32, 8, 384000, 0)
