"""Per-app volume: loopback records the mix before the master volume, so only app sliders matter."""

from pycaw.pycaw import AudioUtilities


def quiet_apps() -> list[str]:
    """Apps whose volume-mixer slider is below 100% or muted."""
    names = []
    for s in AudioUtilities.GetAllSessions():
        if s.Process is None:
            continue
        vol = s.SimpleAudioVolume
        if vol.GetMasterVolume() < 0.999 or vol.GetMute():
            names.append(s.Process.name())
    return sorted(set(names))
