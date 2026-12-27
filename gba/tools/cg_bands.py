"""Pack double-bank CGs and single-bank rotated close-ups under one ROM cap."""

import json
import struct
import subprocess
import sys

import numpy as np

from build_paths import generated_path
from cg_detail_protection import regions_for, tile_positions
from graphics_project import GBA, ContentCache, config, write_changed

sys.path.insert(0, str(GBA.parent / "python_workspace"))
from encode_gba_graphics import load_image, quantize_background
from tile_orientation import orient

# Includes maps and references. Leave room for the renderer inside 1 MB.
BUDGET = config()["budgets"]["cg_band_bytes"]
PRIORITY = {"40_1", "380_1", "190_1", "230_1", "420_1", "420_2", "420_3", "420_4"}
PRIORITY.update(f"421_{i}" for i in range(1, 10))
PRIORITY.update(f"440_{i}" for i in range(13))


def closeup(name, columns):
    # Native 3x camera paths in A1C2 ADV27 and A2C1 ADV26. Include the
    # entire pan, half a rotated tile and rounding of the hardware matrix.
    if name in {f"421_{i}" for i in (1, 2, 3, 4, 5, 7, 8)}:
        angle, x_min, x_max, y_min, y_max = -35, 36, 96, 164, 184
    elif name in {f"440_{i}" for i in (2, 3, 4, 5, 6, 7, 8, 11)}:
        angle, x_min, x_max, y_min, y_max = 45, 180, 180, 224, 224
    else:
        return 0, None
    v, u = np.mgrid[:20, :columns] * 8 + 4
    u -= columns * 4
    v -= 80
    c, s = np.cos(np.deg2rad(angle)), np.sin(np.deg2rad(angle))
    x, y = (c * u - s * v) * 3, (s * u + c * v) * 3
    return angle, (
        (x + x_min < 260) & (x + x_max > -20) & (y + y_min < 180) & (y + y_max > -20)
    ).ravel()


def pack(columns, split, angle, base, views, prefer_regular):
    # Original refs retain H/V bits. New literals are shared across views.
    # Bit 12 marks transparent patterns that need per-pixel palette offset.
    refs = {}
    for turn in range(4):
        for i, tile in enumerate(orient(base, turn)):
            refs.setdefault(tile.tobytes(), i | (turn << 10))
    extra = bytearray()
    size = 8 + 1024 + 20 * columns
    result = bytearray()
    for view in views:
        result.extend(
            struct.pack(
                "<HBBhH",
                columns,
                split if not result else 0,
                int(prefer_regular and not result),
                angle,
                size * len(views) - len(result),
            )
        )
        lookup = np.full((2, 256), 4096, "<u2")
        maps = []
        for i, tiles in enumerate(view):
            local = {}
            for tile in tiles:
                key = tile.tobytes()
                if key not in refs:
                    refs[key] = 512 + len(extra) // 64
                    extra.extend(key)
                ref = refs[key] | (4096 if 0 in key else 0)
                maps.append(local.setdefault(ref, len(local) + 1))
            assert len(local) <= 255
            lookup[i, 1 : len(local) + 1] = list(local)
        result.extend(lookup.tobytes())
        result.extend(bytes(maps))
    assert len(extra) // 64 <= 512
    return bytes(result + extra)


def band(distance, chosen, locked):
    """Drop the cheapest redundant patterns until the bank fits with tile 0 clear."""
    used, inverse = np.unique(chosen, return_inverse=True)
    cost = distance[:, used].copy()
    rows = np.arange(len(cost))
    pinned = np.zeros(len(used), bool)
    pinned[inverse[locked]] = True
    live = np.ones(len(used), bool)
    while live.sum() > 255:
        first = cost[rows, inverse]
        cost[rows, inverse] = np.inf
        other = cost.argmin(axis=1)
        loss = np.bincount(
            inverse, weights=cost[rows, other] - first, minlength=len(used)
        )
        cost[rows, inverse] = first
        loss[pinned | ~live] = np.inf
        drop = loss.argmin()
        live[drop] = False
        cost[:, drop] = np.inf
        inverse = np.where(inverse == drop, other, inverse)
    return used[inverse]


def candidates(name, image, palette, raw, affine, regular):
    colors = np.frombuffer(palette, "<u2").astype(np.int32)
    rgb = np.stack((colors & 31, colors >> 5 & 31, colors >> 10 & 31), axis=1) * 8
    origin = ((512 - image.width) // 2) % 8
    columns = len(affine) // 20
    pixels = np.array(quantize_background(image, rgb[1:]))
    padded = np.pad(pixels, ((0, 0), (origin, columns * 8 - image.width - origin)))
    target = padded.reshape(20, 8, columns, 8).transpose(0, 2, 1, 3).reshape(-1, 64)
    locked = np.zeros(len(target), bool)
    for x, y in tile_positions(
        regions_for(dict(namespace="Stills", appearance=name)), origin
    ):
        locked[y * columns + x] = True

    base = np.frombuffer(raw, np.uint8).reshape(-1, 64)
    cells = np.frombuffer(regular, "<u2")
    refs, assignment = np.unique(cells, return_inverse=True)
    patterns = np.concatenate([orient(base, turn) for turn in range(4)])
    existing = patterns[(refs & 1023) + (refs >> 10) * len(base)]
    table = np.column_stack((rgb, np.r_[0, np.full(111, 255)])).astype(np.float32)
    features = table[target].reshape(len(target), -1)

    def error(tiles):
        return ((features - table[tiles].reshape(features.shape)) ** 2).sum(axis=1)

    old = error(base[np.frombuffer(affine, np.uint8)])
    current = error(existing[assignment])
    assert not current[locked].any()
    # Spend the extra tiles on the most visible substitutions first. Balance
    # the two halves by detail density instead of cutting through a busy face.
    order = np.argsort(-current, kind="stable")
    order = order[current[order] > 0][:240]
    pool = np.concatenate((existing, target[order]))
    centers = table[pool].reshape(len(pool), -1)
    distance = np.maximum(
        0,
        (features**2).sum(1)[:, None] + (centers**2).sum(1) - 2 * features @ centers.T,
    )
    angle, visible = closeup(name, columns)
    zoom = []
    if angle:
        # A rotated line crosses both bands. Give the visible area its own
        # 255-tile dictionary, preserving every quantized pixel in the shot.
        pinned = locked | visible
        priority = target[pinned]
        assert len(priority) <= 255
        others = np.argsort(
            -np.bincount(assignment[~pinned], minlength=len(existing)), kind="stable"
        )
        dictionary = np.concatenate((priority, existing[others[: 255 - len(priority)]]))
        choices = table[dictionary].reshape(len(dictionary), -1)
        zoom_ids = ((choices**2).sum(1) - 2 * features @ choices.T).argmin(1)
        assert np.array_equal(dictionary[zoom_ids[pinned]], priority)
        zoom = [[dictionary[zoom_ids]]]
    weights = 1 + np.sqrt(current / 192)
    split = min(
        range(8, 13),
        key=lambda y: abs(weights[: y * columns].sum() - weights.sum() / 2),
    )
    cut = split * columns
    options = [(0, float(min(old.sum(), current.sum())), b"")]
    for count in (24, 48, 72, 96, 128, 160, 208, 240):
        choices = distance[:, : len(existing) + count].argmin(1)
        banks = [
            band(distance[s], choices[s], locked[s])
            for s in (slice(0, cut), slice(cut, None))
        ]
        indices = np.concatenate(banks)
        score = error(pool[indices])
        assert not score[locked].any()
        if score.sum() < options[-1][1]:
            # Small upgrades benefit affine zooms. Keep an existing clear Mode 0
            # appearance if switching would improve it by less than 1 dB.
            prefer_regular = current.sum() < score.sum() * 10**0.1
            data = pack(
                columns,
                split,
                angle,
                base,
                [[pool[b] for b in banks]] + zoom,
                prefer_regular,
            )
            options.append((len(data), float(score.sum()), data))
        if count >= len(order):
            break
    return options, float(old.sum()), float(current.sum())


def closeup_budget(names):
    chapters = json.loads((GBA / "assets/graphics/catalog.json").read_text())[
        "chapters"
    ]
    exe = generated_path("tools") / "cg_closeups"
    subprocess.run(
        [
            "g++",
            "-std=c++17",
            "-O1",
            "-ffunction-sections",
            "-Wl,--gc-sections",
            "-I" + str(GBA / "src"),
            str(GBA / "tools/cg_closeups.cpp"),
            str(GBA / "src/graphics_data.cpp"),
            str(GBA / "src/graphics_bytes.s"),
            "-Wl,-z,noexecstack",
            str(GBA / "src/stage_player.cpp"),
            "-o",
            str(exe),
        ],
        cwd=GBA / "tools",
        check=True,
    )
    lines = [row["source_lines"] for row in chapters]
    text = "".join(" ".join(map(str, [len(row), *row])) + "\n" for row in lines)
    scan = subprocess.check_output([str(exe)], input=text, text=True)
    shots = set()
    zoom = set()
    for row in scan.splitlines():
        bank, origin, asset, scale, angle, blur = map(int, row.split(","))
        name = names[asset]
        path = chapters[bank]["path"]
        shots.add((path, origin, name, scale, angle))
        if not blur and not angle and "_Trial" not in path:
            zoom.add(name)
    report = "chapter,line,cg,scale_q8,angle_q8\n" + "".join(
        ",".join(map(str, row)) + "\n" for row in sorted(shots)
    )
    write_changed(generated_path("reports/cg-closeups.csv"), report)
    return zoom


def build(inputs, zoom):
    variants = {name: candidates(name, *args) for name, *args in inputs}
    selected = {
        name: len(opts) - 1 if name in PRIORITY else int(name in zoom and len(opts) > 1)
        for name, (opts, _, _) in variants.items()
    }
    room = (
        BUDGET
        - len(variants) * 4
        - sum(variants[k][0][i][0] for k, i in selected.items())
    )
    # Choose by actual reduction in squared error per additional ROM byte.
    while True:
        best = None
        for name, (options, _, _) in variants.items():
            i = selected[name]
            size, error, _ = options[i]
            for j in range(i + 1, len(options)):
                new_size, new_error, _ = options[j]
                delta = new_size - size
                if delta <= room:
                    offer = ((error - new_error) / max(1, delta), name, j, delta)
                    if best is None or offer > best:
                        best = offer
        if best is None:
            break
        _, name, selected_index, delta = best
        selected[name] = selected_index
        room -= delta
    payload = bytearray(4 * len(variants))
    report = {}
    for index, (name, i) in enumerate(selected.items()):
        if not i:
            continue
        options, old, regular = variants[name]
        size, error, data = options[i]
        struct.pack_into("<I", payload, index * 4, len(payload))
        payload.extend(data)
        report[name] = dict(
            bytes=size,
            affine_gain_db=round(10 * np.log10(old / max(1, error)), 2),
            regular_gain_db=round(10 * np.log10(regular / max(1, error)), 2),
        )
    assert len(payload) <= BUDGET
    write_changed(GBA / "assets/graphics/cg-bands.bin", payload)
    write_changed(
        generated_path("reports/cg-bands.json"), json.dumps(report, indent=2) + "\n"
    )
    print("CG bands:", len(report), "images,", len(payload), "bytes")


def main():
    cache = ContentCache()
    imported = json.loads((cache.root / "import.json").read_text())["assets"]
    assets = json.loads((cache.root / "linked/graphics.json").read_text())["assets"]

    def blob(ref):
        return cache.path(ref, ".bin").read_bytes()

    # Match the sorted graphic_regular_images directory in graphics_cpp.py.
    def inputs():
        for key in sorted(assets):
            asset = assets[key]
            if "regular" in asset:
                source = imported[key]
                variant = asset["variants"][0]
                yield (
                    source["appearance"],
                    load_image(cache, source),
                    blob(asset["palette"]),
                    b"".join(map(blob, variant["tiles"])),
                    blob(variant["map"]),
                    blob(asset["regular"]["map"]),
                )

    names = {
        index: imported[key]["appearance"]
        for index, key in enumerate(sorted(assets))
        if "regular" in assets[key]
    }
    build(inputs(), closeup_budget(names))


if __name__ == "__main__":
    main()
