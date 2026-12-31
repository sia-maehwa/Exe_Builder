import tempfile
import unittest
from pathlib import Path

from brakion_hunter.hotkeys import (
    DEFAULT_HOTKEYS, HotkeyConfigStore, hotkey_signature, normalize_config
)


class HotkeyTests(unittest.TestCase):
    def test_default_shortcuts_are_valid(self):
        config = normalize_config(DEFAULT_HOTKEYS)
        self.assertEqual(hotkey_signature(config["start"]), "Ctrl+Alt+F6")
        self.assertEqual(hotkey_signature(config["stop"]), "Ctrl+Alt+F7")
        self.assertEqual(hotkey_signature(config["emergency"]), "Ctrl+Alt+F8")

    def test_duplicate_shortcuts_are_rejected(self):
        config = normalize_config(DEFAULT_HOTKEYS)
        config["stop"] = dict(config["start"])
        with self.assertRaises(ValueError):
            normalize_config(config)

    def test_unknown_key_is_rejected(self):
        config = normalize_config(DEFAULT_HOTKEYS)
        config["start"]["key"] = "Q"
        with self.assertRaises(ValueError):
            normalize_config(config)

    def test_user_can_change_shortcuts(self):
        config = {
            "start": {"modifiers": ["ctrl", "shift"], "key": "F10"},
            "stop": {"modifiers": ["alt", "shift"], "key": "F11"},
            "emergency": {"modifiers": ["ctrl", "alt", "shift"], "key": "PAUSE"},
        }
        normalized = normalize_config(config)
        self.assertEqual(normalized["start"]["key"], "F10")

    def test_settings_roundtrip(self):
        with tempfile.TemporaryDirectory() as directory:
            store = HotkeyConfigStore(Path(directory) / "hotkeys.json")
            config = normalize_config(DEFAULT_HOTKEYS)
            store.save(config)
            loaded = store.load()
            self.assertEqual(loaded, config)


if __name__ == "__main__":
    unittest.main()
