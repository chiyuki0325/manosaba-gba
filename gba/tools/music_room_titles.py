"""Bake the two music-room title layouts as 8-pixel strips."""

import json
import re
from pathlib import Path

root = Path("..")
font = (root / "src/font_data.c").read_text()


def values(symbol):
    return [
        int(s, 16)
        for s in re.findall(
            r"0x[0-9a-fA-F]+", font.split(symbol + " = {")[1].split("};")[0]
        )
    ]


codes = values("font_codes[]")
rows = values("font_rows[][12]")
glyphs = {chr(c): rows[i * 12 : i * 12 + 12] for i, c in enumerate(codes)}
titles = json.loads((root / "assets/music-room/catalog.json").read_text())["tracks"]
pool = {}
strips = []
offsets = [0]


def draw(title, x, right):
    start = x // 8 * 8
    pixels = [[0] * 240 for _ in range(13)]
    for ch in title:
        width = 6 if ord(ch) < 128 else 12
        if x + width > right:
            break
        for ink, d in [(2, 1), (1, 0)]:
            for y, v in enumerate(glyphs[ch]):
                for i in range(width):
                    if v & (0x800 >> i):
                        pixels[y + d][x + i + d] = ink
        x += width
    for left in range(start, x + 1, 8):
        strip = tuple(
            sum(pixel << (2 * i) for i, pixel in enumerate(line[left : left + 8]))
            for line in pixels
        )
        strips.append(pool.setdefault(strip, len(pool)))
    offsets.append(len(strips))


for row in titles:
    draw(row["title"], 43, 228)
    draw(row["title"], 65, 191)


def array(name, items):
    return name + " = {" + ",".join(map(str, items)) + "};\n"


# Four 2-bit pixels expand to four 4bpp palette indices.
palette = (0, 1, 6, 0)
expand = [
    sum(palette[(v >> (2 * i)) & 3] << (4 * i) for i in range(4)) for v in range(256)
]
Path("music_room_titles.inc").write_text(
    array("constexpr uint16_t title_offsets[]", offsets)
    + array("constexpr uint16_t title_strips[]", strips)
    + array("constexpr uint16_t title_words[]", [v for strip in pool for v in strip])
    + array("constexpr uint16_t expand_pixels[]", expand)
)
