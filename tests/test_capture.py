import unittest

from brakion_hunter.capture import WindowInfo


class WindowCaptureModelTests(unittest.TestCase):
    def test_window_label_includes_title_and_handle(self):
        window = WindowInfo(hwnd=12345, title='Roblox')
        self.assertIn('Roblox', window.label)
        self.assertIn('12345', window.label)

    def test_window_info_is_immutable(self):
        window = WindowInfo(hwnd=12345, title='Roblox')
        with self.assertRaises(AttributeError):
            window.hwnd = 67890


if __name__ == '__main__':
    unittest.main()
