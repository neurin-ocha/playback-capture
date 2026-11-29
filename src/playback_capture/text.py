"""Console text in English and Korean: Korean by `--lang ko` or a Korean Windows display language."""

import ctypes
import locale

LANG_KOREAN = 0x12  # primary language id

TEXT: dict[str, dict[str, str]] = {
    "en": {
        "to": "Saving to: {path}",
        "device": "Recording device: {label}",
        "program": "Listening to: {label} ({rate} Hz)",
        "none_named": "No program named {name} is running yet; waiting for it.",
        "none_pid": "No process with PID {pid}.",
        "none_sound": "No program has sound yet; waiting.",
        "cannot": "Cannot capture {label}: {exc}",
        "needs": "Capturing one program needs Windows 10 version 2004 or later; --all records the "
        "whole output.",
        "list_head": "Programs with sound:",
        "list_none": "No program has sound right now.",
        "pick": "Play something: the first program that sounds is recorded. Or type its number "
        "and Enter.",
        "play": "Play the sound now. Recording starts at the first sound and stops by itself.",
        "enter": "(Enter stops early)",
        "picked": "Picked: {label}",
        "bad_pick": "No program number {n}.",
        "waited": "No sound for {minutes:g} min; giving up.",
        "recording": "Recording: {label}",
        "broken": "{label}: capture stopped: {exc}",
        "r_silence": "{seconds:g} s of silence",
        "r_gap": "{seconds:g} s of digital silence",
        "r_length": "{seconds:g} s from the first sound",
        "r_max": "the {minutes:g} min maximum",
        "r_broken": "the capture stopped",
        "stopped": "Stopped: {reason}",
        "nothing": "Nothing was recorded; no file written.",
        "saved": "Saved: {path}",
        "summary": "Length {length}, peak {peak:.1f} dBFS, {rate} Hz",
        "scaled": "The sound went over 0 dBFS; the whole recording was turned down to fit, its "
        "shape unchanged.",
        "low": "Peak below {limit:g} dBFS: the program's own volume or its volume-mixer slider may "
        "be below 100%.",
        "quiet": "Volume-mixer sliders below 100% (the recording is that much quieter): {apps}",
        "all": "Everything on the default output is recorded, notification sounds too.",
        "no_folder": "Folder not found: {path}",
        "key": "Press any key to close.",
    },
    "ko": {
        "to": "저장할 곳: {path}",
        "device": "녹음 장치: {label}",
        "program": "듣는 중: {label} ({rate} Hz)",
        "none_named": "{name} 프로그램이 아직 없습니다. 열리기를 기다립니다.",
        "none_pid": "PID {pid} 프로세스가 없습니다.",
        "none_sound": "소리를 내는 프로그램이 아직 없습니다. 기다립니다.",
        "cannot": "{label}의 소리를 받을 수 없습니다: {exc}",
        "needs": "프로그램 하나만 녹음하려면 Windows 10 2004 이상이 필요합니다. --all은 출력 "
        "전체를 녹음합니다.",
        "list_head": "소리가 있는 프로그램:",
        "list_none": "지금 소리가 있는 프로그램이 없습니다.",
        "pick": "재생하세요: 먼저 소리를 낸 프로그램을 녹음합니다. 번호를 치고 Enter로 고를 "
        "수도 있습니다.",
        "play": "이제 재생하세요. 첫 소리에서 녹음이 시작되고 저절로 멈춥니다.",
        "enter": "(일찍 끝내려면 Enter)",
        "picked": "고름: {label}",
        "bad_pick": "{n}번 프로그램이 없습니다.",
        "waited": "{minutes:g}분 동안 소리가 없어 끝냅니다.",
        "recording": "녹음 중: {label}",
        "broken": "{label}: 녹음이 끊겼습니다: {exc}",
        "r_silence": "{seconds:g}초 동안 조용함",
        "r_gap": "디지털 무음 {seconds:g}초",
        "r_length": "첫 소리부터 {seconds:g}초",
        "r_max": "최대 {minutes:g}분",
        "r_broken": "녹음이 끊김",
        "stopped": "멈춤: {reason}",
        "nothing": "녹음된 소리가 없어 저장하지 않았습니다.",
        "saved": "저장: {path}",
        "summary": "길이 {length}, 최대 레벨 {peak:.1f} dBFS, {rate} Hz",
        "scaled": "소리가 0 dBFS를 넘어, 파형 비율은 그대로 두고 전체를 줄여 저장했습니다.",
        "low": "최대 레벨이 {limit:g} dBFS보다 낮습니다: 프로그램 자체 볼륨이나 볼륨 믹서가 "
        "100%가 아니었을 수 있습니다.",
        "quiet": "볼륨 믹서에서 100%가 아닌 앱(녹음이 그만큼 작아집니다): {apps}",
        "all": "기본 출력으로 나가는 소리가 모두 녹음됩니다. 알림 소리도 들어갑니다.",
        "no_folder": "폴더가 없습니다: {path}",
        "key": "아무 키나 누르면 닫힙니다.",
    },
}


def system_lang() -> str:
    """Korean when the Windows display language is Korean, else English."""
    try:
        lang_id = ctypes.windll.kernel32.GetUserDefaultUILanguage()
    except AttributeError:
        name = (locale.getlocale()[0] or "").lower()
        return "ko" if name.startswith(("ko", "korean")) else "en"
    return "ko" if lang_id & 0x3FF == LANG_KOREAN else "en"


class Say:
    def __init__(self, lang: str) -> None:
        self.words = TEXT[lang]

    def __call__(self, key: str, **values) -> str:
        return self.words[key].format(**values)

    def out(self, key: str, **values) -> None:
        print(self(key, **values), flush=True)
