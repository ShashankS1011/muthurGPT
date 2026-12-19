import os
import sys
from types import SimpleNamespace

import pytest

ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import muthur_gpt  # noqa: E402,F401  (registers plugins)


class FakeConfig(dict):
    """Minimal stand-in for app_config.Config."""
    def get(self, key, default=None):
        return super().get(key, default)

    def set(self, key, value, set_new=False):
        self[key] = value


class FakeTerminal:
    def __init__(self):
        self.lines = []

    def print_instant(self, text):
        self.lines.append(text)

    def print_hbar(self, character="▀"):
        pass

    def play_sound(self, name):
        return None


def make_args(**overrides):
    base = dict(debug=False, plugin_name="montero", mute=True, api_key=None,
                provider=None, model=None, base_url=None, debug_errors=False,
                save_file=None, no_menu=False, no_check=True)
    base.update(overrides)
    return SimpleNamespace(**base)


@pytest.fixture
def fake_config():
    return FakeConfig


@pytest.fixture
def fake_terminal():
    return FakeTerminal()
