"""Hold a Windows idle-sleep request only while a local sweep is active."""
from contextlib import contextmanager
import os


@contextmanager
def active_sweep():
    if os.name != "nt":
        yield False
        return
    import ctypes
    change = ctypes.windll.kernel32.SetThreadExecutionState
    change.argtypes = [ctypes.c_uint32]
    change.restype = ctypes.c_uint32
    previous = change(0x80000001)  # ES_CONTINUOUS | ES_SYSTEM_REQUIRED
    try:
        yield bool(previous)
    finally:
        if previous:
            change(previous)
