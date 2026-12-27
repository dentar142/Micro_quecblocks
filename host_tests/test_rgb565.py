"""CLI regression coverage for host-side image conversion."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

try:
    from PIL import Image
except ImportError:
    Image = None

SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "rgb565_image.py"


@unittest.skipIf(Image is None, "host conversion requires Pillow")
class ImageConversionTests(unittest.TestCase):
    def test_source_preserved_and_output_big_endian(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "red.png"
            target = source.with_suffix(".rgb565")
            Image.new("RGB", (1, 1), "red").save(source)
            original = source.read_bytes()
            cmd = [sys.executable, str(SCRIPT), str(source)]
            result = subprocess.run(cmd + [str(source)], capture_output=True)
            self.assertEqual(source.read_bytes(), original)
            self.assertNotEqual(result.returncode, 0)
            subprocess.run(cmd + [str(target)], check=True, capture_output=True)
            self.assertEqual(target.read_bytes(), bytes.fromhex("f800"))
