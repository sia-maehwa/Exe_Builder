import tempfile
import unittest
from pathlib import Path

from brakion_hunter.core import AppSettingsStore, NormalizedRegion, ProfileStore, parse_countdown


class CoreTests(unittest.TestCase):
    def test_region_roundtrip_at_different_resolutions(self):
        region = NormalizedRegion.from_pixels((100, 50, 500, 250), (1000, 500))
        self.assertEqual(region.to_pixels((2000, 1000)), (200, 100, 1000, 500))

    def test_invalid_region(self):
        with self.assertRaises(ValueError):
            NormalizedRegion(-0.1, 0, 0.5, 0.5)

    def test_countdown_formats(self):
        self.assertEqual(parse_countdown('02:15'), 135)
        self.assertEqual(parse_countdown('1분 20초'), 80)
        self.assertEqual(parse_countdown('45초'), 45)
        self.assertIsNone(parse_countdown('02:99'))

    def test_profile_persists(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'profiles.json'
            store = ProfileStore(path)
            store.set_region('Monitor 1|1920x1080|1.00', 'boss_timer', NormalizedRegion(0.1, 0.1, 0.3, 0.2))
            loaded = ProfileStore(path)
            self.assertIsNotNone(loaded.get_region('Monitor 1|1920x1080|1.00', 'boss_timer'))


    def test_ui_settings_default_is_off(self):
        with tempfile.TemporaryDirectory() as directory:
            store = AppSettingsStore(Path(directory) / "ui_settings.json")
            self.assertFalse(store.load()["always_on_top"])

    def test_ui_settings_persists_always_on_top(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "ui_settings.json"
            store = AppSettingsStore(path)
            store.save({"always_on_top": True})
            loaded = AppSettingsStore(path).load()
            self.assertTrue(loaded["always_on_top"])

    def test_ui_settings_handles_invalid_json(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "ui_settings.json"
            path.write_text("{broken", encoding="utf-8")
            self.assertFalse(AppSettingsStore(path).load()["always_on_top"])


if __name__ == '__main__':
    unittest.main()