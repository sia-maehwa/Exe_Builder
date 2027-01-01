import tempfile
import unittest
from pathlib import Path

from PIL import Image

from brakion_hunter.icon import ICO_SIZES, render_icon, save_ico


class IconTests(unittest.TestCase):
    def test_render_sizes_and_transparent_corners(self):
        for size in (16, 32, 64, 256):
            image = render_icon(size)
            self.assertEqual(image.size, (size, size))
            self.assertEqual(image.mode, 'RGBA')
            # The rounded-square mask leaves the very corner transparent.
            self.assertEqual(image.getpixel((0, 0))[3], 0)
            # The centre dot is opaque.
            self.assertEqual(image.getpixel((size // 2, size // 2))[3], 255)

    def test_save_ico_contains_every_size(self):
        with tempfile.TemporaryDirectory() as folder:
            path = save_ico(Path(folder) / 'nested' / 'app.ico')
            self.assertTrue(path.exists())
            with Image.open(path) as icon:
                self.assertEqual(set(icon.ico.sizes()), set(iCO_SIZES))


if __name__ == '__main__':
    unittest.main()
