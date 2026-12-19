import os

from muthur_gpt import muthur_terminal
from muthur_gpt.path_utils import PathResolver
from tests.conftest import FakeConfig


def make_terminal(mute=True):
    config = FakeConfig(default_speed=0, force_upper_case=True, text_to_speech=False,
                        map_speed=0)
    return muthur_terminal.MuthurTerminal(config, PathResolver("montero"), mute)


def test_mute_does_not_crash(capsys):
    term = make_terminal(mute=True)
    term.print_reply("hello <IMG:NOPE> world")
    out = capsys.readouterr().out
    assert "HELLO" in out and "[IMAGE NOPE CORRUPTED]" in out


def test_missing_audio_library_forces_mute(monkeypatch):
    monkeypatch.setattr(muthur_terminal, "WaveObject", None)
    assert make_terminal(mute=False).mute is True


def test_broken_audio_device_mutes(monkeypatch):
    class Broken:
        @staticmethod
        def from_wave_file(path):
            raise OSError("no /dev/snd")

    monkeypatch.setattr(muthur_terminal, "WaveObject", Broken)
    term = make_terminal(mute=False)
    playback = term.play_sound("beep")
    assert playback.is_playing() is False
    assert term.mute is True


def test_terminal_size_fallback(monkeypatch):
    monkeypatch.delenv("COLUMNS", raising=False)
    monkeypatch.delenv("LINES", raising=False)

    def no_tty(*a, **k):
        raise OSError("not a tty")
    monkeypatch.setattr(os, "get_terminal_size", no_tty)
    term = make_terminal()
    assert (term.width, term.height) == (80, 24)


def test_linux_without_dev_snd_mutes_up_front(monkeypatch):
    class Never:
        @staticmethod
        def from_wave_file(path):
            raise AssertionError("ALSA must not be touched")

    monkeypatch.setattr(muthur_terminal, "WaveObject", Never)
    monkeypatch.setattr(muthur_terminal.sys, "platform", "linux")
    real_exists = os.path.exists
    monkeypatch.setattr(muthur_terminal.os.path, "exists",
                        lambda p: False if p == "/dev/snd" else real_exists(p))
    term = make_terminal(mute=False)
    assert term.mute is True
    term.play_sound("beep")
