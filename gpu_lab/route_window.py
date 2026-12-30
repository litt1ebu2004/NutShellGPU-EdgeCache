"""Convert a square window from the routed DEF into a sparse connectivity probe.

Only two-point signal routes and named adjacent vias are included. This is a
replay of occupied edges, not a dump of the router's available search edges.
"""
import argparse
import re
import struct
from pathlib import Path


def extract(path, side):
    pattern = re.compile(
        r"\s*(?:\+ ROUTED|NEW) (li1|met[1-5]) \( (\d+) (\d+)(?: \d+)? \) "
        r"(?:\( (\d+|\*) (\d+|\*)(?: \d+)? \)|([LM]\dM\d\w*))\s*;?\s*"
    )
    segments = []
    xs, ys = set(), set()
    with path.open() as stream:
        for line in stream:
            if line.startswith("DIEAREA "):
                x0, y0, x1, y1 = map(int, re.findall(r"-?\d+", line))
                cx, cy = (x0+x1)//2, (y0+y1)//2
            if line.startswith("NETS "):
                break
        for line in stream:
            if line.startswith("END NETS"):
                break
            match = pattern.fullmatch(line)
            if not match:
                continue
            layer, x, y, xx, yy, via = match.groups()
            x, y = int(x), int(y)
            xx = x if via or xx == "*" else int(xx)
            yy = y if via or yy == "*" else int(yy)
            if max(abs(x-cx), abs(xx-cx), abs(y-cy), abs(yy-cy)) > side//2:
                continue
            z = 0 if layer == "li1" else int(layer[-1])
            if via:
                z = 0 if via.startswith("L1M1") else int(via[1])
                if z >= 5 or int(via[3]) != z+1:
                    continue
            elif (x == xx) == (y == yy):
                continue
            xs.update((x, xx))
            ys.update((y, yy))
            segments.append((x, y, xx, yy, z, via))
    if not segments:
        raise ValueError("no supported routes in window")
    xi = {x: i for i, x in enumerate(sorted(xs))}
    yi = {y: i for i, y in enumerate(sorted(ys))}
    nx, ny = len(xs), len(ys)
    edges = bytearray(nx * ny * 6)
    for x, y, xx, yy, z, via in segments:
        a, b = sorted((xi[x], xi[xx]))
        c, d = sorted((yi[y], yi[yy]))
        base = (z*ny + c)*nx + a
        if via:
            edges[base] |= 64
        elif a != b:
            for i in range(b-a):
                edges[base+i] |= 16
        else:
            for i in range(d-c):
                edges[base+i*nx] |= 32
    print(f"{len(segments)} DEF records, {nx} x {ny} x 6 nodes")
    return struct.pack("<III", nx, ny, 6) + edges


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--side", type=int, default=120000, help="window side in DEF units")
    args = parser.parse_args()
    args.output.write_bytes(extract(args.source, args.side))
