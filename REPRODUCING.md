# Reproduction guide

## Offline evidence

Run `python3 analysis/reproduce.py` from this repository. It writes the following files.

| File | Unit and interpretation |
| --- | --- |
| runs.csv | Whole-process elapsed seconds, peak host KiB, control ID, reduction in percent and final DEF hash. Blocks begin at IDs 1, 4, 7, 11 and 17. |
| iterations.csv | 21 integer-second iteration records per run, reported violations, wire length in micrometers and via count. Setup, final outputs and rounding make their sum different from process time. |
| grids.csv | Warm prepacked calls in microseconds from the 95-second capture. Filter out IDs beginning with window for the 28 real grids. Direct and mask times are nanoseconds per expansion. |
| workers.csv | 42 completed workers in the separate 190-second capture. Empty cells mark unavailable measurements. Two interrupted workers are excluded. IDs are local to this capture. |
| paired.csv | 32 pairs of medians in milliseconds for Single versus pageable CUDA including packing. The lower column is the per-grid hindsight minimum. |
| phases.csv | Runs 11-22. Wall seconds for iterations 0, 1-3 and 4-20, residual process time, aggregate DRT wall and CPU seconds, and CPU / wall ratio. |
| clocks.csv | CPU and wall seconds at all 21 iterations of the two mirrored blocks. |
| progress.csv | Ten violation reports per iteration for each of the 12 mirrored routes. |
| reversal.csv | For each cached mode, reverse gap to Off minus forward gap to Off. Positive seconds mean the relative result got worse. DRT totals overlap iteration times. |

The archive `measurements/raw.zip` contains original measurements and scripts' expected directory layout. The home directory in a few log paths was anonymized. The Python driver only replays the analysis. It verifies recorded digests and parses the 462 end-of-iteration records. The paper's profile is available inside the archive at `gpu_lab/profile-final/functions.txt`. The nested study grid archive is for optional replay. No script executes archived router binaries.

For the lookup experiment, compare per-grid medians over repeated traces. For the reuse calculation compare cached expansions times the paired per-expansion saving against observed CPU packing plus construction. For the hindsight calculation sum the lower of the two measured medians per grid, divide by the sum of the Single times and subtract from one. This uses fixed observations and excludes scheduling overhead. The GPU path in this calculation uses pageable host memory.

In blocks D and E only one thread-local policy line survived in each process log. Its counts and accumulated build time are incomplete. The smoke mode called check performs exhaustive bit comparisons on GCD only. The diagnostic captures deliberately end at a timeout. They are excluded from all full-stage timing comparisons.

## Repeating the routing experiments

Full-stage replay requires an existing course checkout under `~/NutShellGPUbackend-main`, a compatible WSL2 GPU setup, Docker with GPU access, and a matching course build. These are external dependencies. A clean clone alone supports offline analysis and paper compilation.

* OpenROAD revision b16bda7e82721d10566ff7e2b68f1ff0be9f9e38, Release, GCC 13.3, CMake/Ninja. The build needs OR-Tools, OpenROAD dependencies, CUDA Driver headers and NVRTC 12.8.
* Local Docker image `nutshell-drt-runtime:b16bda7`, Sky130A PDK and the globally routed design at `baseline_student/work/5_grt.odb`. The expected checkpoint SHA-256 is `dc0e15ad7ebcd467c8ec470e2b213be218b28e011c469c8b132352b1ac0a12cd`.
* The existing `gpu_lab/build-course` must contain source, obj including compile_commands.json and the original Ninja build, bin/openroad-original, bin/openroad-cache, pdk, cuda and ortools. The container sees those paths under /build. The V3 script uses the CUDA-enabled object tree with the original cache patch installed.
* To inspect the first implementation see gpu_lab/course.patch, apply_edges.sh and build_course.sh. The latter is a historical container script that expects a provisioned build environment and deps-ready marker. Use NvrtcOnly.cmake in the CMake search path when linking against wheel-provided NVRTC. The upstream design snapshot and preparation Tcl files are supplied for reference. For generating a design use the complete course flow and its directory layout. Generating another checkpoint may change the design and hashes.

With those prerequisites present, start block D from the **artifact root** in Ubuntu. The absolute path is important because the launcher changes working directory.

```bash
bash "$PWD/gpu_lab/v3/run.sh"
```

The script writes to a new directory in the course checkout. It links two replacement objects ahead of the existing libraries, leaving the main build read-only. The generated DrtEdgeMasks.cpp and header are included next to build.py for direct inspection. The script uses two CPUs, two OpenROAD threads and 9 GiB RAM. It runs five GCD smoke modes before six serial full routes. Allow several hours. To inspect progress in another terminal:

```bash
cd ~/NutShellGPUbackend-main
result=$(cat gpu_lab/latest-v3)
cat "$result/summary.csv"
test -f "$result/complete" && echo ALL_DONE
```

The reverse block used the same openroad-v3 executable (verified SHA-256), the same course runtime, and the same input hashes. The in-container script gpu_lab/v3/reverse.sh expects a fresh /result with the original openroad-v3, cache_smoke.tcl and work/5_grt.odb. It repeats smoke tests and runs Off, CUDA, CPU, Adaptive, Pinned and Single. It is not a standalone host launcher. The raw records are under gpu_lab/v3/reverse inside the archive.

The first binary implements off, cpu, gpu, verify and auto. The V3 binary implements off, cpu, gpu, single, pinned, adaptive and check. The Auto path in the first binary still builds small grids on CPU. Adaptive skips them. Never combine the original executable and the off mode into one baseline.

Historical launchers in gpu_lab were executed inside the course checkout. Some use the earlier CUDA location /tmp/nutshell-drt-tools. The separate Auto script is an in-container command expecting /result/controls.csv and a prepared work directory. See the study and lifetime subdirectory notes for capture and replay instructions.

## Final ablation and device sweep

Run `python3 analysis/v4.py` after the offline analysis. It reads the recorded hashes, time files and logs in `measurements/v4` and checks 147 iteration records against the first historical route. It verifies the 930 device trials against their group medians. The SHA file records the original binary, input and seven DEF digests. The files themselves are excluded.

| Output in measurements/v4 | Meaning |
| --- | --- |
| routes.csv | Summed worker build seconds, routing phase seconds, action counts, expansions on bypassed grids and admissions changed relative to the cutoff |
| iterations.csv | Integer-second clocks and routing output per iteration |
| contrasts.csv | Wall savings are reference minus candidate. Build and bypass changes are candidate minus reference. |
| sensitivity.csv | Admission errors and estimated excess worker milliseconds at 2 ns per node and three assumed query savings. Decisions remain fixed. |

The following optional commands require the course environment described above. Run from the artifact root. Each short experiment overwrites its corresponding local measurement CSVs, so use a fresh checkout to preserve the archived results.

```bash
bash gpu_lab/v4/replay.sh
bash gpu_lab/v4/short.sh
```

The seven full routes take several hours. Use `bash "$PWD/gpu_lab/v4/run.sh"` to repeat the recorded order. Set `MODES=""` for a build and smoke checks only. See [V4 details](gpu_lab/v4/README.md). The build generator reads the V3 sources and injects the shared policy and counters into a separate binary. Block F has different instrumentation from D and E.

## Paper

Compile paper/sigplan.tex twice with pdfLaTeX and a TeX installation that includes acmart and pgfplots. No BibTeX pass or separate figure files are needed. The repository URL is defined once in CodeURL. After choosing the GitHub project, set it with `python3 analysis/set_repository.py OWNER/REPOSITORY` or edit that line manually. Update the anonymous author block before a named submission.

