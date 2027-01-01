import unittest

from brakion_hunter.combat import CombatState
from brakion_hunter.theme import STATE_COLORS, state_color


class ThemeTests(unittest.TestCase):
    def test_every_combat_state_has_a_colour(self):
        for state in CombatState:
            self.assertIn(state, STATE_COLORS)
            color = state_color(state)
            self.assertRegex(color, r'^#[0-9a-fA-F]{6}$')

    def test_unknown_state_falls_back_to_muted(self):
        self.assertEqual(state_color('unknown'), state_color(CombatState.WAITING))


if __name__ == '__main__':
    unittest.main()
