"""Encode ordinary scenery for the same two 8bpp tile banks used by CGs."""

from concurrent.futures import ProcessPoolExecutor
import json
import struct

import numpy as np

from build_paths import generated_path
from cg_bands import pack
from encode_gba_graphics import load_image, nearest, quantize_background
from graphics_project import ContentCache, GBA, write_changed


def reduce_tiles(tiles, colors):
    """Ward clustering, followed by palette-constrained centroid refinement."""
    unique, counts = np.unique(tiles, axis=0, return_counts=True)
    if len(unique) <= 255:
        return tiles
    centers = colors[unique].reshape(len(unique), -1)
    weight = counts.astype(np.float32)
    norms = (centers**2).sum(1)
    # Increment in total squared pixel error if two groups become one.
    cost = np.maximum(0, norms[:, None] + norms - 2 * centers @ centers.T)
    cost /= 1 / weight[:, None] + 1 / weight
    np.fill_diagonal(cost, np.inf)
    live = np.ones(len(unique), bool)
    for _ in range(len(unique) - 255):
        a, b = divmod(int(cost.argmin()), len(cost))
        total = weight[a] + weight[b]
        centers[a] += (centers[b] - centers[a]) * (weight[b] / total)
        weight[a] = total
        live[b] = False
        cost[b, :] = cost[:, b] = np.inf
        merged = ((centers - centers[a]) ** 2).sum(1) / (1 / weight + 1 / total)
        merged[~live] = np.inf
        merged[a] = np.inf
        cost[a, :] = cost[:, a] = merged

    def snap(centroids):
        return (
            nearest(centroids.reshape(-1, 4), colors).reshape(-1, 64).astype(np.uint8)
        )

    dictionary = snap(centers[live])
    points = colors[tiles].reshape(len(tiles), -1)
    for _ in range(3):
        labels = nearest(points, colors[dictionary].reshape(len(dictionary), -1))
        sums = np.zeros((len(dictionary), points.shape[1]), np.float32)
        np.add.at(sums, labels, points)
        counts = np.bincount(labels, minlength=len(dictionary))
        used = counts > 0
        updated = snap(sums[used] / counts[used, None].astype(np.float32))
        if np.array_equal(updated, dictionary):
            break
        dictionary = updated
    return dictionary[nearest(points, colors[dictionary].reshape(len(dictionary), -1))]


def encode(spec):
    root, source, asset = spec
    cache = ContentCache(root)

    def blob(key):
        return cache.path(key, ".bin").read_bytes()

    image = load_image(cache, source)
    variant = asset["variants"][0]
    palette = np.frombuffer(blob(asset["palette"]), "<u2").astype(np.int32)
    rgb = np.stack((palette & 31, palette >> 5 & 31, palette >> 10 & 31), axis=1) * 8
    colors = np.column_stack((rgb, np.r_[0, np.full(len(rgb) - 1, 255)])).astype(
        np.float32
    )
    origin = ((512 - image.width) // 2) % 8
    columns = (image.width + origin + 7) // 8
    left = (512 - image.width) // 16
    full = np.frombuffer(blob(variant["map"]), np.uint8).reshape(64, 64)
    base = np.frombuffer(b"".join(map(blob, variant["tiles"])), np.uint8).reshape(
        -1, 64
    )
    old = base[full[22:42, left : left + columns].ravel()]
    pixels = np.array(quantize_background(image, rgb[1:]))
    padded = np.pad(pixels, ((0, 0), (origin, columns * 8 - image.width - origin)))
    target = padded.reshape(20, 8, columns, 8).transpose(0, 2, 1, 3).reshape(-1, 64)

    def error(tiles):
        return float(((colors[tiles] - colors[target]) ** 2).sum(dtype=np.float64))

    before = best = error(old)
    result = b""
    split = 0
    # Moving a split further into a band that already fits exactly cannot
    # improve it. Retain the last exact row count on each side.
    for row in range(255 // columns, 21 - 255 // columns):
        halves = [
            reduce_tiles(part, colors) for part in np.split(target, [row * columns])
        ]
        restored = np.concatenate(halves)
        score = error(restored)
        if score < best:
            assert np.array_equal(restored == 0, target == 0)
            best, split = score, row
            result = pack(columns, row, 0, base, [halves], False)
    return result, dict(
        name=source["appearance"],
        bytes=len(result),
        split=split * 8,
        error_reduction=round(1 - best / before, 5) if before else 0,
    )


def build(cache):
    sources = json.loads((cache.root / "import.json").read_text())["assets"]
    assets = json.loads((cache.root / "linked/graphics.json").read_text())["assets"]
    selected = {
        i: (cache.root, sources[k], assets[k])
        for i, k in enumerate(sorted(assets))
        if assets[k]["kind"] == "bg" and sources[k].get("namespace") == "MainBackground"
    }
    payload = bytearray(4 * len(assets))
    rows = []
    with ProcessPoolExecutor(max_workers=6) as pool:
        for index, (data, report) in zip(selected, pool.map(encode, selected.values())):
            if data:
                struct.pack_into("<I", payload, index * 4, len(payload))
                payload.extend(data)
            rows.append(dict(asset=index, **report))
    write_changed(GBA / "assets/graphics/background-bands.bin", payload)
    write_changed(
        generated_path("reports/background-bands.json"),
        json.dumps(rows, indent=2) + "\n",
    )
    print(
        "Backgrounds:",
        sum(bool(row["bytes"]) for row in rows),
        "of",
        len(rows),
        len(payload),
        "bytes",
    )


if __name__ == "__main__":
    build(ContentCache())
