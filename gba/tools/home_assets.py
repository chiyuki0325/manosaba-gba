"""Compile title art, menu rows and control guide pages for the GBA."""
import json
import struct
from pathlib import Path

import numpy as np
from PIL import Image

from build_paths import generated_path
from controls_guide import PAGES, guide_page
from image_encoding import UI_COLORS, rgb555, tiles
from start_menu_mockups import MAIN_ITEMS, background, menu_row, row_box
from story import compress
from title_screen_mockups import art, prompt

GBA = Path(__file__).resolve().parents[1]
OUT = GBA / "assets/home"


def menu_palette(images):
    sample = Image.new("RGB", (sum(im.width for im in images), 160))
    x = 0
    for im in images:
        sample.paste(im, (x, 0))
        x += im.width
    extra = sample.quantize(colors=240, method=Image.Quantize.MEDIANCUT).getpalette()[:720]
    colors = UI_COLORS + [tuple(extra[i:i+3]) for i in range(0, 720, 3)]
    return struct.pack("<256H", *map(rgb555, colors))


def quantize(im, palette):
    # Index zero is transparent. Match only opaque colors, in the hardware color space.
    packed = np.frombuffer(palette, dtype="<u2").astype(np.int16)
    colors = (packed[:, None] >> np.array([0, 5, 10], np.int16)) & 31
    pixels = np.asarray(im) >> 3
    unique, inverse = np.unique(pixels.reshape(-1, 3), axis=0, return_inverse=True)
    distances = ((unique[:, None, :] - colors[None, 1:, :]) ** 2).sum(axis=2)
    indices = (distances.argmin(axis=1) + 1).astype(np.uint8)
    return Image.fromarray(indices[inverse].reshape(pixels.shape[:2]))


def main():
    base = background()
    rows = []
    for settings in (False, True):
        group = []
        for row in range(len(MAIN_ITEMS)):
            x, y, w, h = row_box(settings, row)
            pair = []
            for selected in (False, True):
                im = base.copy()
                menu_row(im, settings, row, selected)
                pair.append(im.crop((x, y, x + w, y + h)).convert("RGB"))
            group.append((x, y, w, h, pair))
        rows.append(group)

    guides = [guide_page(i) for i in range(len(PAGES))]
    menu = base.convert("RGB")
    palette = menu_palette([menu, *guides, *[im for group in rows for *_, pair in group for im in pair]])
    # Keep the original two title screens independent of the menu's color distribution.
    title_palette = (OUT / "title.pal").read_bytes()
    binary = bytearray(title_palette)
    decl = ['#include "home_art.h"', 'namespace manosaba {', 'extern const uint8_t home_bytes[];']

    def put(data):
        binary.extend(bytes(-len(binary) % 4))
        offset = len(binary)
        binary.extend(data)
        return offset

    def picture(name, im, colors, palette_offset):
        raw = tiles(quantize(im, colors), 8)
        blocks = []
        for start in range(0, len(raw), 4096):
            part = raw[start:start + 4096]
            packed = compress(part)
            codec = int(len(packed) < len(part))
            offset = put(packed if codec else part)
            blocks.append(f"{{home_bytes+{offset},{codec}}}")
        decl.append(f"static const ui_picture_block {name}[]={{" + ",".join(blocks) + "};")
        return f"{{reinterpret_cast<const uint16_t*>(home_bytes+{palette_offset}),nullptr,{name}}}"

    titles = [picture(f"title_{i}", prompt(art(i)), title_palette, 0) for i in (1, 2)]
    offset = put(palette)
    menu_entry = picture("menu_blocks", menu, palette, offset)
    pages = [picture(f"guide_{i}", im, palette, offset) for i, im in enumerate(guides)]
    decl += [
        "const ui_picture home_titles[2]={" + ",".join(titles) + "};",
        "const ui_picture home_menu=" + menu_entry + ";",
        "const ui_picture home_guide[]={" + ",".join(pages) + "};",
    ]
    groups = []
    for group in rows:
        entries = []
        for x, y, w, h, pair in group:
            offsets = [put(quantize(im, palette).tobytes()) for im in pair]
            entries.append("{" + ",".join(f"{{home_bytes+{pos},{w},{h},{x},{y}}}" for pos in offsets) + "}")
        groups.append("{" + ",".join(entries) + "}")
    shape = f"home_rows[2][{len(MAIN_ITEMS)}][2]"
    decl += ["const home_row_art " + shape + "={" + ",".join(groups) + "};", "}"]
    (GBA / "src/home_art.cpp").write_text("\n".join(decl) + "\n")
    (OUT / "home.bin").write_bytes(binary)
    (GBA / "src/home_bytes.s").write_text(
        '.section .rodata.home_bytes,"a",%progbits\n.balign 4\n.global _ZN8manosaba10home_bytesE\n'
        '_ZN8manosaba10home_bytesE:\n.incbin "../assets/home/home.bin"\n'
    )
    (GBA / "src/home_art.h").write_text(
        '#pragma once\n#include "ui_picture.h"\nnamespace manosaba {\n'
        'struct home_row_art {const uint8_t* pixels;uint16_t width,height;uint8_t x,y;};\n'
        f'extern const ui_picture home_titles[2],home_menu,home_guide[{len(pages)}];\n'
        f'extern const home_row_art {shape};\n' + '}\n'
    )
    report = dict(bytes=len(binary), title="prebaked logo and A start", palette=256, guide_pages=len(pages))
    generated_path("reports/home-art.json").write_text(json.dumps(report, indent=2) + "\n")
    print("Home assets", len(binary))


if __name__ == "__main__":
    main()
