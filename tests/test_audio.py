from datetime import datetime

import numpy as np
import soundfile as sf

from playback_capture.audio import free_path, is_sound, save, target_path, trim

RATE = 48000
NOW = datetime(2026, 11, 29, 21, 30, 5)


def tone(seconds: float, amp: float = 0.5) -> np.ndarray:
    t = np.arange(int(seconds * RATE)) / RATE
    mono = amp * np.sin(2 * np.pi * 440 * t)
    return np.stack([mono, mono], axis=1).astype(np.float32)


def silence(seconds: float) -> np.ndarray:
    return np.zeros((int(seconds * RATE), 2), np.float32)


def test_sound_starts_above_minus_50_dbfs():
    assert is_sound(tone(0.1, 0.01))
    assert not is_sound(tone(0.1, 0.001))
    assert not is_sound(silence(0.1))


def test_trim_cuts_both_ends_and_keeps_the_pads():
    x = np.concatenate([silence(2), tone(3), silence(4)])
    assert abs(len(trim(x, RATE)) / RATE - (0.02 + 3 + 0.5)) < 0.01


def test_trim_keeps_a_quiet_gap_inside():
    x = np.concatenate([tone(1), silence(2), tone(1)])
    assert abs(len(trim(x, RATE)) / RATE - 4.0) < 0.01


def test_trim_of_silence_is_empty():
    assert len(trim(silence(1), RATE)) == 0


def test_a_folder_gets_a_date_time_name(tmp_path):
    assert target_path(tmp_path, NOW) == tmp_path / "recording-20261129-213005.flac"
    assert target_path(tmp_path / "new", NOW) == tmp_path / "new" / "recording-20261129-213005.flac"


def test_a_file_name_keeps_its_stem(tmp_path):
    assert target_path(tmp_path / "take.flac", NOW) == tmp_path / "take.flac"
    assert target_path(tmp_path / "take.wav", NOW) == tmp_path / "take.flac"


def test_an_existing_file_is_never_overwritten(tmp_path):
    flac = tmp_path / "take.flac"
    assert free_path(flac, wav=False) == flac
    flac.write_bytes(b"")
    assert free_path(flac, wav=False) == tmp_path / "take-2.flac"
    (tmp_path / "take-2.wav").write_bytes(b"")
    assert free_path(flac, wav=False) == tmp_path / "take-2.flac"
    assert free_path(flac, wav=True) == tmp_path / "take-3.flac"


def test_save_writes_flac24_only_by_default(tmp_path):
    saved = save(tone(1, 0.9), RATE, tmp_path / "a.flac", seed=0)
    f = sf.info(saved.flac)
    assert (f.format, f.subtype, f.samplerate, f.channels) == ("FLAC", "PCM_24", RATE, 2)
    assert saved.wav is None and not (tmp_path / "a.wav").exists()
    back, _ = sf.read(saved.flac)
    assert np.max(np.abs(back - tone(1, 0.9))) < 1e-6
    assert not saved.scaled and abs(saved.peak_dbfs - 20 * np.log10(0.9)) < 0.01
    assert abs(saved.seconds - 1.0) < 1e-9


def test_save_with_wav_adds_a_dithered_16_bit_twin(tmp_path):
    saved = save(tone(1, 0.5), RATE, tmp_path / "a.flac", wav=True, seed=0)
    w = sf.info(saved.wav)
    assert saved.wav == tmp_path / "a.wav"
    assert (w.format, w.subtype, w.samplerate, w.channels) == ("WAV", "PCM_16", RATE, 2)
    back, _ = sf.read(saved.wav)
    error = back - tone(1, 0.5)
    assert np.max(np.abs(error)) <= 2 / 32768
    assert np.std(error) > 0.2 / 32768, "dither noise is there"


def test_dither_of_digital_silence_stays_within_one_step(tmp_path):
    saved = save(np.concatenate([tone(0.1), silence(1)]), RATE, tmp_path / "s.flac", True, 0)
    back, _ = sf.read(saved.wav, dtype="int16")
    assert np.max(np.abs(back[int(0.2 * RATE) :])) <= 1


def test_save_scales_overs_down(tmp_path):
    saved = save(tone(1, 1.5), RATE, tmp_path / "a.flac", seed=0)
    back, _ = sf.read(saved.flac)
    assert saved.scaled and np.max(np.abs(back)) <= 0.999 + 1e-6
