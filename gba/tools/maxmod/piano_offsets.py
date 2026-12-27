"""Resolve shared piano PCM addresses in the compacted Maxmod soundbank."""

import re
import struct
from pathlib import Path

bank = Path("bn_audio_soundbank.bin").read_bytes()
modules = re.findall(
    r"MUSIC_MODULE\((\w+)\)", Path("../src/music_modules.inc").read_text()
)
samples, songs = struct.unpack_from("<HH", bank)
offsets = struct.unpack_from(f"<{samples + songs}I", bank, 12)


def piano_samples(name):
    # Both modules are single-instrument piano. Read their sample-info tables.
    module = offsets[samples + modules.index(name)] + 8
    assert bank[module + 1] == 1
    info = struct.unpack_from(f"<{bank[module + 2]}I", bank, module + 276 + 4)
    return {struct.unpack_from("<H", bank, module + entry + 10)[0] for entry in info}


# Six adjacent samples plus one shared treble sample. Keep the range
# test out of the inner loop and leave the soundbank bytes untouched.
first, *middle, last, top = sorted(piano_samples("bgm044") | piano_samples("bgm009"))
assert [first, *middle, last] == list(range(first, first + 6))
for key, index in (("FIRST", first), ("LAST", last), ("TOP", top)):
    print(f"#define PIANO_{key} {offsets[index] + 20}")
