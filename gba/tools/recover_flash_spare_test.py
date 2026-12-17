import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

from recover_flash_spare import HEADER, PAGE, spare_page


def full_image():
    data = bytearray(b'\xff' * (32 * PAGE))
    for page in range(32):
        slot = page if page < 29 else 0 if page == 29 else 29
        start = page * PAGE
        at = start + (64 if slot == 28 else 256)
        data[at:at + 4] = struct.pack('<I', page)
        HEADER.pack_into(data, start, b'MNSV', page + 1, 123, zlib.crc32(data[start + 64:at + 4]),
                         5, 4, 0, slot, 0, 0)
        struct.pack_into('<I', data, start + 24, zlib.crc32(data[start:start + 24]))
        data[start + 63] = 0xa5
    return data


class Recovery(unittest.TestCase):
    def test_new_image_only(self):
        image = full_image()
        image[24] ^= 1
        tool = Path(__file__).with_name('recover_flash_spare.py')
        with tempfile.TemporaryDirectory() as tmp:
            src, dst = Path(tmp) / 'original.sav', Path(tmp) / 'copy.sav'
            src.write_bytes(image)
            run = lambda *args: subprocess.run([sys.executable, tool, src, *args], capture_output=True)
            self.assertEqual(run().returncode, 0)
            self.assertFalse(dst.exists())
            self.assertNotEqual(run('--output', src).returncode, 0)
            self.assertEqual(run('--output', dst).returncode, 0)
            self.assertNotEqual(run('--output', dst).returncode, 0)
            self.assertEqual(src.read_bytes(), image)
            self.assertEqual(dst.read_bytes(), b'\xff' * PAGE + image[PAGE:])

    def test_only_superseded_header(self):
        image = full_image()
        image[24] ^= 1
        self.assertEqual(spare_page(image), 0)
        for at in (PAGE + 24, 29 * PAGE + 256, 30 * PAGE + 16):
            bad = bytearray(image)
            bad[at] ^= 1
            with self.assertRaises(ValueError):
                spare_page(bad)

    def test_never_drop_the_latest_record(self):
        image = full_image()
        image[29 * PAGE + 24] ^= 1
        with self.assertRaises(ValueError):
            spare_page(image)


if __name__ == '__main__':
    unittest.main()
