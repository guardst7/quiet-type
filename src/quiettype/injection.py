"""Unicode text injection. No clipboard, shell, elevated helper, or auto-focus."""

from __future__ import annotations

import ctypes
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass


class InjectionError(RuntimeError):
    pass


class FocusChanged(InjectionError):
    pass


def _xdotool(*args: str, text: str | None = None) -> str:
    try:
        result = subprocess.run(
            ["xdotool", *args],
            input=text,
            text=True,
            capture_output=True,
            check=True,
            timeout=3,
        )
        return result.stdout.strip()
    except (OSError, subprocess.SubprocessError) as exc:
        raise InjectionError(
            "Desktop typing failed. Check that xdotool is installed and X11 is in use."
        ) from exc


def support_error() -> str:
    if sys.platform == "win32":
        return ""
    if not sys.platform.startswith("linux"):
        return "Cross-app dictation supports Windows and Linux Mint (X11)."
    if os.environ.get("XDG_SESSION_TYPE", "").lower() == "wayland" or not os.environ.get("DISPLAY"):
        return "Cross-app typing requires an X11 session. On Mint, sign out and select Cinnamon on Xorg. Recording and imports also work on Wayland."
    if not shutil.which("xdotool"):
        return "Install xdotool for cross-app typing: sudo apt install xdotool"
    return ""


if sys.platform == "win32":
    from ctypes import wintypes

    _user = ctypes.WinDLL("user32", use_last_error=True)
    _user.GetForegroundWindow.restype = wintypes.HWND
    _user.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    _user.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    _user.GetAsyncKeyState.argtypes = [ctypes.c_int]
    _user.GetAsyncKeyState.restype = ctypes.c_short

    class _Mouse(ctypes.Structure):
        _fields_ = [
            ("dx", wintypes.LONG),
            ("dy", wintypes.LONG),
            ("mouseData", wintypes.DWORD),
            ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ctypes.c_size_t),
        ]

    class _Keyboard(ctypes.Structure):
        _fields_ = [
            ("wVk", wintypes.WORD),
            ("wScan", wintypes.WORD),
            ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ctypes.c_size_t),
        ]

    class _Hardware(ctypes.Structure):
        _fields_ = [
            ("uMsg", wintypes.DWORD),
            ("wParamL", wintypes.WORD),
            ("wParamH", wintypes.WORD),
        ]

    class _Payload(ctypes.Union):
        _fields_ = [("ki", _Keyboard), ("mi", _Mouse), ("hi", _Hardware)]

    class _Input(ctypes.Structure):
        _anonymous_ = ("payload",)
        _fields_ = [("type", wintypes.DWORD), ("payload", _Payload)]

    _user.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(_Input), ctypes.c_int]
    _user.SendInput.restype = wintypes.UINT

    def _send(events: list) -> None:
        array = (_Input * len(events))(*events)
        if _user.SendInput(len(array), array, ctypes.sizeof(_Input)) != len(array):
            raise InjectionError(
                "Windows blocked typing. Use a normal, non-administrator target application."
            )

    def _key(vk: int, scan: int = 0, flags: int = 0):
        return _Input(type=1, ki=_Keyboard(wVk=vk, wScan=scan, dwFlags=flags))


def foreground() -> tuple[str, str, int]:
    if sys.platform == "win32":
        hwnd = _user.GetForegroundWindow()
        pid = wintypes.DWORD()
        _user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        buffer = ctypes.create_unicode_buffer(512)
        _user.GetWindowTextW(hwnd, buffer, len(buffer))
        return str(hwnd or 0), buffer.value, pid.value
    error = support_error()
    if error:
        raise InjectionError(error)
    window = _xdotool("getactivewindow")
    return window, _xdotool("getwindowname", window), int(_xdotool("getwindowpid", window))


@dataclass
class Target:
    window: str
    title: str
    pid: int

    @classmethod
    def capture(cls) -> Target:
        error = support_error()
        if error:
            raise InjectionError(error)
        window, title, pid = foreground()
        if pid == os.getpid() or window == "0":
            raise InjectionError(
                "Click Activate, then switch to the text field in your destination app during the countdown."
            )
        return cls(window, title, pid)

    def active(self) -> bool:
        try:
            window, _, pid = foreground()
            return window == self.window and pid == self.pid
        except InjectionError:
            return False

    def check(self) -> None:
        if not self.active():
            raise FocusChanged(
                "Destination changed. Dictation stopped; any remaining text is in the preview."
            )

    def write(self, text: str) -> None:
        for offset in range(0, len(text), 32):
            self.check()
            chunk = text[offset : offset + 32]
            if sys.platform == "win32":
                if any(
                    _user.GetAsyncKeyState(key) & 0x8000 for key in [0x10, 0x11, 0x12, 0x5B, 0x5C]
                ):
                    raise InjectionError(
                        "A modifier key is held. Release it and activate dictation again."
                    )
                events = []
                for char in chunk:
                    if char == "\n":
                        events.extend([_key(0x0D), _key(0x0D, flags=2)])
                    else:
                        encoded = char.encode("utf-16-le")
                        for i in range(0, len(encoded), 2):
                            unit = int.from_bytes(encoded[i : i + 2], "little")
                            events.extend([_key(0, unit, 4), _key(0, unit, 6)])
                _send(events)
            else:
                # stdin keeps literal text out of shell parsing and process arguments.
                _xdotool("type", "--clearmodifiers", "--delay", "0", "--file", "-", text=chunk)

    def erase(self, count: int) -> None:
        if not 0 <= count <= 3000:
            raise InjectionError("Deletion exceeded the session safety limit.")
        for offset in range(0, count, 16):
            self.check()
            batch = min(16, count - offset)
            if sys.platform == "win32":
                _send([e for _ in range(batch) for e in [_key(0x08), _key(0x08, flags=2)]])
            else:
                _xdotool(
                    "key", "--clearmodifiers", "--repeat", str(batch), "--delay", "0", "BackSpace"
                )
