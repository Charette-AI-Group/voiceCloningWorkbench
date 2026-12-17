"""The version Windows reads from the packaged app's launcher, as Active Control Beam & Plate's.

Without one, VoiceCloningWorkbench.exe > Properties > Details shows no version
at all, and neither does anything that asks Windows rather than the app. The
launcher gets its stamp from assembly attributes that tools/buildBundle.py
writes from appConfig, and buildBundle reads it back from the built file to
prove it landed.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path


def versionTuple(version: str) -> tuple[int, int, int, int]:
    """"0.9.0" -> (0, 9, 0, 0): Windows wants exactly four numbers.

    Anything after the numbers, as in "1.0.0rc1", is dropped rather than
    refused; the full text still goes into the informational version.
    """
    numbers = [int(part) for part in re.findall(r"\d+", version.split("-")[0])[:4]]
    if not numbers:
        raise ValueError(f"no version numbers in {version!r}")
    return tuple((numbers + [0, 0, 0, 0])[:4])  # type: ignore[return-value]


def readFileVersion(executable: Path) -> str | None:
    """The fixed file version Windows reports for a built .exe, as "a.b.c.d"; None if absent."""
    if sys.platform != "win32":
        return None
    import ctypes
    from ctypes import wintypes

    version = ctypes.windll.version
    path = str(executable)
    size = version.GetFileVersionInfoSizeW(path, None)
    if not size:
        return None
    buffer = ctypes.create_string_buffer(size)
    if not version.GetFileVersionInfoW(path, 0, size, buffer):
        return None
    pointer = ctypes.c_void_p()
    length = wintypes.UINT()
    if not version.VerQueryValueW(buffer, "\\", ctypes.byref(pointer), ctypes.byref(length)):
        return None

    class FixedInfo(ctypes.Structure):
        _fields_ = [(name, wintypes.DWORD) for name in (
            "signature", "strucVersion", "fileVersionMS", "fileVersionLS",
            "productVersionMS", "productVersionLS", "fileFlagsMask", "fileFlags",
            "fileOS", "fileType", "fileSubtype", "fileDateMS", "fileDateLS",
        )]

    info = ctypes.cast(pointer, ctypes.POINTER(FixedInfo)).contents
    return ".".join(str(part) for part in (
        info.fileVersionMS >> 16, info.fileVersionMS & 0xFFFF,
        info.fileVersionLS >> 16, info.fileVersionLS & 0xFFFF,
    ))
