import ctypes
import sys

import pytest

from quiettype import injection


def test_target_change_prevents_injection(monkeypatch):
    target = injection.Target("first", "Scratch editor", 42)
    monkeypatch.setattr(injection, "foreground", lambda: ("second", "Other window", 43))
    with pytest.raises(injection.FocusChanged):
        target.write("Do not deliver this")


def test_deletion_safety_bound_is_enforced():
    target = injection.Target("first", "Scratch editor", 42)
    with pytest.raises(injection.InjectionError, match="safety limit"):
        target.erase(3001)


@pytest.mark.skipif(sys.platform != "win32", reason="Windows ABI")
def test_windows_unicode_surrogates_and_explicit_newline(monkeypatch):
    target = injection.Target("first", "Scratch editor", 42)
    monkeypatch.setattr(injection.Target, "check", lambda _: None)
    monkeypatch.setattr(injection._user, "GetAsyncKeyState", lambda _: 0)
    captured = []
    monkeypatch.setattr(injection, "_send", lambda events: captured.extend(events))
    target.write("Aé😀\n")
    assert ctypes.sizeof(injection._Input) == (40 if ctypes.sizeof(ctypes.c_void_p) == 8 else 28)
    assert len(captured) == 10
    assert [event.ki.wScan for event in captured[:8:2]] == [65, 233, 0xD83D, 0xDE00]
    assert captured[-2].ki.wVk == 0x0D


@pytest.mark.skipif(sys.platform != "win32", reason="Windows modifier handling")
def test_held_modifier_stops_typing(monkeypatch):
    target = injection.Target("first", "Scratch editor", 42)
    monkeypatch.setattr(injection.Target, "check", lambda _: None)
    monkeypatch.setattr(injection._user, "GetAsyncKeyState", lambda _: 0x8000)
    with pytest.raises(injection.InjectionError, match="modifier"):
        target.write("text")


def test_linux_process_runner_uses_stdin_without_a_shell(monkeypatch):
    calls = []

    def run(argv, **kwargs):
        calls.append((argv, kwargs))
        return type("Result", (), {"stdout": ""})()

    monkeypatch.setattr(injection.subprocess, "run", run)
    injection._xdotool("type", "--file", "-", text="$(literal); `text`")
    argv, options = calls[0]
    assert argv == ["xdotool", "type", "--file", "-"]
    assert options["input"] == "$(literal); `text`"
    assert not options.get("shell", False)
