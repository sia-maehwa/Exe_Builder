import unittest

from brakion_hunter.combat import (
    BossTemplateTracker, CombatAnalyzer, CombatState, HealthBarReader, TemplateMatch
)


class CombatTests(unittest.TestCase):
    def test_detects_boss_by_name(self):
        analyzer = CombatAnalyzer()
        result = analyzer.analyze('브라키온', 0.95, now=1.0)
        self.assertTrue(result.boss_visible)
        self.assertEqual(result.state, CombatState.BOSS_FOUND)

    def test_detects_name_with_spaces(self):
        analyzer = CombatAnalyzer()
        result = analyzer.analyze('브라 키 온', 0.9, now=1.0)
        self.assertTrue(result.name_match)

    def test_detects_damage_from_health_delta(self):
        analyzer = CombatAnalyzer()
        analyzer.analyze('브라키온', 0.90, now=1.0)
        result = analyzer.analyze('브라키온', 0.86, now=2.0)
        self.assertEqual(result.state, CombatState.DAMAGE_CONFIRMED)
        self.assertLess(result.health_delta, 0)

    def test_low_health_is_only_suspected_defeat(self):
        analyzer = CombatAnalyzer()
        result = analyzer.analyze('브라키온', 0.01, now=1.0)
        self.assertEqual(result.state, CombatState.DEFEAT_SUSPECTED)
        self.assertIn('처치 표시', result.recommendation)

    def test_lost_target_is_not_called_defeated(self):
        analyzer = CombatAnalyzer(lost_after_frames=2)
        analyzer.analyze('브라키온', 0.5, now=1.0)
        analyzer.analyze('', None, TemplateMatch(False), now=2.0)
        result = analyzer.analyze('', None, TemplateMatch(False), now=3.0)
        self.assertEqual(result.state, CombatState.TARGET_LOST)
        self.assertNotEqual(result.state, CombatState.DEFEAT_SUSPECTED)

    def test_template_match_without_name(self):
        analyzer = CombatAnalyzer()
        result = analyzer.analyze('', None, TemplateMatch(True, 0.9, (10, 20, 30, 40)), now=1.0)
        self.assertTrue(result.boss_visible)

    def test_template_tracker_without_template(self):
        tracker = BossTemplateTracker()
        from PIL import Image
        result = tracker.match(Image.new('RGB', (64, 64)))
        self.assertFalse(result.found)

    def test_health_reader_rejects_tiny_crop(self):
        from PIL import Image
        self.assertIsNone(HealthBarReader().read(Image.new('RGB', (4, 1))))


if __name__ == '__main__':
    unittest.main()