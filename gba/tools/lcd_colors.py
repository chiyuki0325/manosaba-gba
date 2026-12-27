"""Build the GBA BGR555 compensation table for the original LCD."""

from pathlib import Path
from struct import Struct

single = Struct("f")


def f32(x):
    return single.unpack(single.pack(x))[0]


# Slot uses the GBA correction in libretro/mgba e31759b, libretro.c.
# Match its single-precision rounding before fitting the inverse.
linear = [f32(f32(x * f32(1 / 31)) ** f32(3.2)) for x in range(32)]
curve = [31 * (x / 31) ** 0.69 for x in range(32)]


def simulate(color):
    r, g, b = (linear[(color >> shift) & 31] for shift in (0, 5, 10))

    def channel(a, d, e):
        x = f32(f32(f32(a) * r) + f32(f32(d) * g))
        x = f32(f32(0.94) * f32(x + f32(f32(e) * b)))
        return int(f32(31 * f32(max(0, x) ** f32(1 / f32(2.2)))) + 0.5)

    return channel(0.82, 0.24, -0.06), channel(0.125, 0.665, 0.21), channel(0.195, 0.075, 0.73)


def compensate(color, display):
    r, g, b = ((color >> shift) & 31 for shift in (0, 5, 10))
    if r == g == b:
        return int(curve[r] + 0.5) * 0x421

    gray = (2 * curve[r] + 5 * curve[g] + curve[b]) / 8

    def candidates(c):
        start = min(31, max(0, int(gray + 1.35 * (curve[c] - gray) + 0.5)))
        return [(v, (v - start) ** 2) for v in range(max(0, start - 3), min(31, start + 3) + 1)]

    # Penalize large departures from the initial gamma/saturation adjustment.
    red, green, blue = candidates(r), candidates(g), candidates(b)
    best = float("inf")
    for x, dx in red:
        for y, dy in green:
            for z, dz in blue:
                index = x | (y << 5) | (z << 10)
                rr, gg, bb = display[index]
                error = (r - rr) ** 2 + (g - gg) ** 2 + (b - bb) ** 2
                score = 5 * error + dx + dy + dz
                if score < best:
                    best, result = score, index
    return result


if __name__ == "__main__":
    colors = range(32768)
    display = [simulate(c) for c in colors]
    table = [compensate(c, display) for c in colors]
    Path("lcd_colors.inc").write_text(
        "".join(",".join(map(str, table[i : i + 16])) + ",\n" for i in range(0, len(table), 16))
    )
