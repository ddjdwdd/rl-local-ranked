import pytest

from meta_agent import chat_brain


@pytest.fixture(autouse=True)
def _default_chat_settings(monkeypatch, tmp_path):
    """Tests never read the user's data/settings.json (launcher toggles): defaults = chat on, auto-FF on."""
    monkeypatch.setattr(chat_brain, "SETTINGS", tmp_path / "no_settings.json")
