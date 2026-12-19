"""Remove XM startup rests while preserving the timing of the repeating score."""

import argparse
from copy import deepcopy
import json
import struct

from music_entry_latency import GBA, decode, measure


def pack(pattern):
    assert 0 < len(pattern) <= 256
    data = bytearray()
    for row in pattern:
        for cell in row:
            data.append(128 | sum(1 << i for i, v in enumerate(cell) if v))
            data.extend(v for v in cell if v)
    return struct.pack("<IBHH", 9, 0, len(pattern), len(data)) + data


def silent(row):
    return not any(1 <= cell[0] <= 96 for cell in row)


def trim(path, entries):
    orders, patterns, _, _ = xm = decode(path)
    starts = {e[key] for e in entries for key in ("intro_order", "direct_loop_order")}
    if not any(measure(xm, start)["first_note_on_seconds"] for start in starts):
        return
    data = path.read_bytes()
    restart = struct.unpack_from("<H", data, 66)[0]
    offset = 60 + struct.unpack_from("<I", data, 60)[0]
    header = bytearray(data[:offset])
    blocks = []
    for _ in patterns:
        length, _, _, size = struct.unpack_from("<IBHH", data, offset)
        blocks.append(data[offset : offset + length + size])
        offset += length + size
    # Each affected pattern occurs once. Preserve untouched packed cells and PCM.
    assert sorted(orders) == list(range(len(patterns)))
    score = [patterns[i] for i in orders]
    if all(silent(row) for row in score[0]):
        assert restart == 1 and orders[0] == 0
        assert not any(any(cell) for row in score[0] for cell in row)
        assert not any(cell[3] == 11 for pat in score for row in pat for cell in row)
        score.pop(0)
        blocks.pop(0)
        orders = [k - 1 for k in orders[1:]]
        restart = 0
        struct.pack_into("<HH", header, 64, len(orders), restart)
        struct.pack_into("<H", header, 70, len(blocks))
        header[80 : 81 + len(orders)] = bytes(orders) + b"\0"
        starts = {0}
        for entry in entries:
            for key in ("story_default_order", "direct_loop_order", "loop_order"):
                assert entry[key] == 1
                entry[key] = 0

    for start in sorted(starts):
        pattern = score[start]
        cut = next(i for i, row in enumerate(pattern) if not silent(row))
        if not cut:
            continue
        lead = pattern[:cut]
        del pattern[:cut]
        # Only key-offs and tempo/global-volume resets can precede the first note.
        for row in lead:
            for channel, (note, instrument, volume, fx, value) in enumerate(row):
                assert (
                    note in (0, 97)
                    and not instrument
                    and not volume
                    and fx in (0, 15, 16)
                )
                if fx:
                    cell = pattern[0][channel]
                    assert not cell[3] and not cell[4]
                    cell[3:] = fx, value
        blocks[orders[start]] = pack(pattern)
        if start != restart:
            continue
        # Rotate the loop so a fresh start attacks immediately. Keep the same
        # rest (including key-offs) after the last note on subsequent passes.
        score[-1].extend(lead)
        blocks[orders[-1]] = pack(score[-1])
        if start:
            # Continuous playback still needs the rest after each real intro.
            # The alternative Bgm013 intro jumps over Bgm012 via Bxx.
            for i, intro in enumerate(score[:start]):
                jump = next((cell for cell in intro[-1] if cell[3] == 11), None)
                if i + 1 != start and not jump:
                    continue
                intro.extend(deepcopy(lead))
                if jump:
                    assert jump[4] == start
                    target = next(c for c in intro[-1] if not any(c))
                    target[3:] = jump[3:]
                    jump[3:] = 0, 0
                blocks[orders[i]] = pack(intro)
    return header + b"".join(blocks) + data[offset:]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--write", action="store_true", help="update the XM inputs and runtime manifest"
    )
    args = parser.parse_args()
    manifest = GBA / "assets/music/runtime.json"
    config = json.loads(manifest.read_text())
    groups = {}
    for entry in config["entries"] + config["part_overrides"]:
        groups.setdefault(entry["asset"], []).append(entry)
    edits = {}
    for asset, entries in groups.items():
        path = GBA / "audio" / (asset + ".xm")
        result = trim(path, entries)
        if result:
            edits[path] = result
            print(path.name)
    print(len(edits), "modules")
    if args.write and edits:
        for path, data in edits.items():
            path.write_bytes(data)
        manifest.write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
