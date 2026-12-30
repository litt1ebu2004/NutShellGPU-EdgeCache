"""Offline geometry probe for the course sky130hd route.def. Run in WSL with Python 3.

Use only ordinary two-point met1 signal/clock routes with default end extensions.
Sample nearby pairs, including same-net pairs. Return signed projection overlaps
in database units, not DRC decisions. No CUDA toolkit or Python packages needed.
"""
import argparse
import ctypes as ct
import re
from array import array
from collections import defaultdict
from pathlib import Path


def rectangles(path):
    # Course tech LEF: met1 WIDTH 0.14 um. Standard half-width end caps.
    half = 70
    segment = re.compile(
        r"\s*(?:\+ ROUTED|NEW) met1 \( (\d+) (\d+) \) \( (\d+|\*) (\d+|\*) \)\s*;?\s*"
    )
    with path.open() as stream:
        units_ok = False
        for line in stream:
            if line.startswith("UNITS DISTANCE MICRONS"):
                units_ok = line.split()[3] == "1000"
            if line.startswith("NETS "):
                break
        if not units_ok:
            raise ValueError("Expected the course DEF with 1000 DBU per micron")
        for line in stream:
            if line.startswith("END NETS"):
                break
            match = segment.fullmatch(line)
            if not match:
                continue
            x, y, end_x, end_y = match.groups()
            x, y = int(x), int(y)
            x2 = x if end_x == "*" else int(end_x)
            y2 = y if end_y == "*" else int(end_y)
            if (x == x2) != (y == y2):
                yield (min(x, x2)-half, min(y, y2)-half, max(x, x2)+half, max(y, y2)+half)


def nearby_pairs(path, limit):
    # Use a 1 um spatial grid. Each earlier rectangle is emitted at most once
    # per query, even if both boxes span multiple bins.
    bins = defaultdict(list)
    pairs = array("i")
    for idx, rect in enumerate(rectangles(path)):
        left, bottom, right, top = rect
        seen = set()
        for x in range(left // 1000, right // 1000 + 1):
            for y in range(bottom // 1000, top // 1000 + 1):
                bucket = bins[x, y]
                for prior_idx, prior in bucket:
                    if prior_idx not in seen:
                        seen.add(prior_idx)
                        pairs.extend(prior)
                        pairs.extend(rect)
                        if len(pairs) >= 8 * limit:
                            return pairs
                bucket.append((idx, rect))
    return pairs


# CUDA driver JIT compiles PTX for the current GPU. A thread reads two boxes
# and returns overlap along each axis. A negative overlap means a gap.
PTX = b"""
.version 7.0
.target sm_70
.address_size 64
.visible .entry projections(.param .u64 boxes, .param .u64 result, .param .u32 count) {
    .reg .pred done;
    .reg .b32 r<15>;
    .reg .b64 ptr<4>;
    mov.u32 r0, %ctaid.x;
    mov.u32 r1, %ntid.x;
    mov.u32 r2, %tid.x;
    mad.lo.u32 r0, r0, r1, r2;
    ld.param.u32 r1, [count];
    setp.ge.u32 done, r0, r1;
    @done ret;
    ld.param.u64 ptr0, [boxes];
    ld.param.u64 ptr1, [result];
    mul.wide.u32 ptr2, r0, 32;
    mul.wide.u32 ptr3, r0, 8;
    add.u64 ptr0, ptr0, ptr2;
    add.u64 ptr1, ptr1, ptr3;
    ld.global.v4.s32 {r3,r4,r5,r6}, [ptr0];
    ld.global.v4.s32 {r7,r8,r9,r10}, [ptr0+16];
    min.s32 r11, r5, r9;
    max.s32 r12, r3, r7;
    min.s32 r13, r6, r10;
    max.s32 r14, r4, r8;
    sub.s32 r11, r11, r12;
    sub.s32 r13, r13, r14;
    st.global.v2.s32 [ptr1], {r11,r13};
    ret;
}
"""


def gpu_projections(pairs):
    driver = ct.CDLL("libcuda.so.1")
    def call(api, *args):
        rc = getattr(driver, api)(*args)
        if rc:
            error = ct.c_char_p()
            driver.cuGetErrorString(rc, ct.byref(error))
            raise RuntimeError(f"{api}: {rc} {error.value}")

    call("cuInit", 0)
    name = ct.create_string_buffer(128)
    call("cuDeviceGetName", name, len(name), 0)
    print("GPU:", name.value.decode())
    context = ct.c_void_p()
    call("cuCtxCreate_v2", ct.byref(context), 0, 0)
    try:
        module, func = ct.c_void_p(), ct.c_void_p()
        call("cuModuleLoadData", ct.byref(module), PTX)
        call("cuModuleGetFunction", ct.byref(func), module, b"projections")
        count = ct.c_uint(len(pairs) // 8)
        out = array("i", [0]) * (2 * count.value)
        src, dst = ct.c_uint64(), ct.c_uint64()
        nbytes = ct.c_size_t(len(pairs) * pairs.itemsize)
        outbytes = ct.c_size_t(len(out) * out.itemsize)
        call("cuMemAlloc_v2", ct.byref(src), nbytes)
        call("cuMemAlloc_v2", ct.byref(dst), outbytes)
        call("cuMemcpyHtoD_v2", src, ct.c_void_p(pairs.buffer_info()[0]), nbytes)
        params = (ct.c_void_p * 3)(ct.addressof(src), ct.addressof(dst), ct.addressof(count))
        call("cuLaunchKernel", func, (count.value+255)//256, 1, 1, 256, 1, 1, 0, None, params, None)
        call("cuCtxSynchronize")
        call("cuMemcpyDtoH_v2", ct.c_void_p(out.buffer_info()[0]), dst, outbytes)
        return out
    finally:
        call("cuCtxDestroy_v2", context)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("route", type=Path, nargs="?", default=Path("baseline_student/def/route.def"))
    parser.add_argument("--limit", type=int, default=65536)
    args = parser.parse_args()
    if args.limit < 1:
        parser.error("--limit must be positive")
    pairs = nearby_pairs(args.route, args.limit)
    if not pairs:
        parser.error("No eligible met1 segment pairs")
    projections = gpu_projections(pairs)
    for i in range(len(pairs)//8):
        ax, ay, bx, by, cx, cy, dx, dy = pairs[8*i:8*i+8]
        expected = min(bx, dx)-max(ax, cx), min(by, dy)-max(ay, cy)
        actual = tuple(projections[2*i:2*i+2])
        if actual != expected:
            raise ValueError(f"Pair {i}: GPU {actual} vs CPU {expected}")
    print(f"met1 pairs checked: {len(pairs)//8}, CPU/GPU mismatches: 0")


if __name__ == "__main__":
    main()
