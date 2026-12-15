"""Check the cutout masks that the board and shadow passes share."""
from pathlib import Path
import unittest

from PIL import Image, ImageChops


class PlantMaterialTest(unittest.TestCase):
    def test_palm_fronds_keep_whole_leaflets(self):
        tools = Path(__file__).resolve().parent
        textures = tools.parent / 'data/models/board/textures/vegetation'
        for name in ('palm-frond-cutout', 'date-palm-frond-cutout'):
            with self.subTest(name=name):
                source = tools / 'materials/vegetation' / name / 'sources' / f'{name}.png'
                with Image.open(source) as study, Image.open(textures / f'{name}_albedo.png') as material:
                    self.assertEqual(study.size, material.size)
                    # Allow edge bias, but an opaque leaflet must survive the half-alpha cutout.
                    solid = study.getchannel('A').point(lambda a: 255 if a == 255 else 0)
                    visible = material.getchannel('A').point(lambda a: 255 if a >= 128 else 0)
                    missing = ImageChops.subtract(solid, visible)
                    self.assertIsNone(missing.getbbox(), 'The exported mask cuts into the leaflets')


if __name__ == '__main__':
    unittest.main()
