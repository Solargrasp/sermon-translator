"""Helper programs (Ollama, the graphics-card speech engine) that must never outlive the app.

On Windows every helper is put in a "job" that Windows itself closes when Sermon Translator
exits, for any reason: normal quit, crash, or End task in Task Manager. Closing the job ends
the helper *and every program it started* (Ollama starts a separate "runner" that loads the
model; stopping only `ollama serve` used to leave the runner holding files open on the USB
drive, so Windows refused to eject it).

On Mac/Linux helpers get their own process group, which `stop` ends as a whole.
"""
from __future__ import annotations

import logging
import os
import signal
import subprocess
import sys

log = logging.getLogger(__name__)

NO_WINDOW = 0x08000000  # CREATE_NO_WINDOW: no console window pops up
_job = None  # Windows job handle; kept open for the life of the app


def _windows_job():
    """A job object whose processes are all killed when the app's last handle to it closes."""
    global _job
    if _job is not None:
        return _job
    import ctypes
    from ctypes import wintypes

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateJobObjectW.restype = wintypes.HANDLE
    k32.CreateJobObjectW.argtypes = (wintypes.LPVOID, wintypes.LPCWSTR)
    k32.SetInformationJobObject.argtypes = (wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD)
    k32.AssignProcessToJobObject.argtypes = (wintypes.HANDLE, wintypes.HANDLE)

    class IO_COUNTERS(ctypes.Structure):
        _fields_ = [(n, ctypes.c_ulonglong) for n in ("ReadOperationCount", "WriteOperationCount",
                    "OtherOperationCount", "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]

    class BASIC_LIMIT(ctypes.Structure):
        _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                    ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                    ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD),
                    ("SchedulingClass", wintypes.DWORD)]

    class EXTENDED_LIMIT(ctypes.Structure):
        _fields_ = [("BasicLimitInformation", BASIC_LIMIT), ("IoInfo", IO_COUNTERS),
                    ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                    ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]

    job = k32.CreateJobObjectW(None, None)
    if not job:
        raise ctypes.WinError(ctypes.get_last_error())
    info = EXTENDED_LIMIT()
    info.BasicLimitInformation.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if not k32.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info)):  # 9 = extended limits
        raise ctypes.WinError(ctypes.get_last_error())
    _job = (k32, job)
    return _job


def spawn(cmd: list[str], **kwargs) -> subprocess.Popen:
    """Start a helper program that is guaranteed to end with the app (see module docstring)."""
    if sys.platform == "win32":
        kwargs["creationflags"] = kwargs.get("creationflags", 0) | NO_WINDOW
        proc = subprocess.Popen(cmd, **kwargs)
        try:
            k32, job = _windows_job()
            if not k32.AssignProcessToJobObject(job, int(proc._handle)):
                log.warning("Couldn't attach %s to the app's job; it is stopped by stop() only", cmd[0])
        except Exception:
            log.exception("Windows job object unavailable")
        return proc
    return subprocess.Popen(cmd, start_new_session=True, **kwargs)


def stop(proc: subprocess.Popen | None, timeout: float = 5.0) -> None:
    """End a helper and everything it started."""
    if proc is None or proc.poll() is not None:
        return
    try:
        if sys.platform == "win32":
            # /T: the whole tree (e.g. Ollama's model runner), /F: right away.
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True,
                           timeout=timeout, creationflags=NO_WINDOW)
        else:
            os.killpg(proc.pid, signal.SIGTERM)
        proc.wait(timeout=timeout)
    except Exception:
        try:
            if sys.platform != "win32":
                os.killpg(proc.pid, signal.SIGKILL)
            proc.kill()
        except Exception:
            pass
