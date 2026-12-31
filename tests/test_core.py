import tempfile
import unittest
from pathlib import Path

from brakion_hunter.core import NormalizedRegion, ProfileStore, parse_countdown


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


if __name__ == '__main__':
    unittest.main()