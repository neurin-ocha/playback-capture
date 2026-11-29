"""Which programs to capture: by name, by PID, or every program that has an audio session.

A program is captured at its root process with all its children, because many play their sound
from a child process (a browser's audio service, a launcher's player). The root of a process is
the topmost process above it with the same exe name.
"""

import os
from collections.abc import Callable, Mapping

import psutil

Snapshot = Mapping[int, tuple[int, str]]  # pid -> (parent pid, exe name)


def exe_name(name: str) -> str:
    """`firefox`, `Firefox.exe` -> `firefox.exe`."""
    name = name.strip().lower()
    return name if name.endswith(".exe") else f"{name}.exe"


def root_of(pid: int, procs: Snapshot) -> int:
    seen = {pid}
    name = procs[pid][1].lower()
    while True:
        ppid = procs[pid][0]
        parent = procs.get(ppid)
        if parent is None or ppid in seen or parent[1].lower() != name:
            return pid
        seen.add(ppid)
        pid = ppid


def roots_named(name: str, procs: Snapshot) -> dict[int, str]:
    """Root PID -> exe name for every running copy of the program `name`."""
    wanted = exe_name(name)
    return {root_of(pid, procs): n for pid, (_, n) in procs.items() if n.lower() == wanted}


def roots_of(pids: list[int], procs: Snapshot) -> dict[int, str]:
    """Root PID -> exe name for the processes `pids` (those still running)."""
    return {root_of(p, procs): procs[p][1] for p in pids if p in procs}


def snapshot() -> dict[int, tuple[int, str]]:
    return {
        p.info["pid"]: (p.info["ppid"] or 0, p.info["name"] or "")
        for p in psutil.process_iter(["pid", "ppid", "name"])
    }


def session_pids() -> list[int]:
    """PIDs of the processes that have an audio session on the default output device (the
    programs listed in the volume mixer), this program left out."""
    from pycaw.pycaw import AudioUtilities

    own = os.getpid()
    pids = []
    for s in AudioUtilities.GetAllSessions():
        pid = s.ProcessId
        if pid and pid != own and pid not in pids:
            pids.append(pid)
    return pids


def by_name(name: str) -> Callable[[], dict[int, str]]:
    return lambda: roots_named(name, snapshot())


def by_pid(pid: int) -> Callable[[], dict[int, str]]:
    def find() -> dict[int, str]:
        try:
            return {pid: psutil.Process(pid).name()}
        except psutil.Error:
            return {}

    return find


def with_sessions() -> dict[int, str]:
    return roots_of(session_pids(), snapshot())
