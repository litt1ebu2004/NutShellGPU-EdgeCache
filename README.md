# NutShellGPU Edge Cache

**Reuse-Aware Topology Caching for NutShellGPU Detailed Routing on CPUs and GPUs**

In OpenROAD, constructing an edge mask costs one pass over a grid. Each later expansion can use that mask. We predict expansions per node from completed grids, including bypasses, then decide whether to build. For admitted grids a separate policy compares the single-pass CPU builder with a pinned CUDA gather. The CPU retains the priority queue, dynamic checks and repairs.

[Paper](paper/sigplan.tex) · [Online policy](gpu_lab/v4/Policy.h) · [CUDA kernel](gpu_lab/v3/DrtEdgeMasks.cpp) · [Block F records](measurements/v4) · [Reproduction guide](REPRODUCING.md)

## Block F results

Each mode ran once in the order shown on one checkpoint. Build seconds sum worker times and can overlap. Wall seconds cover the routing process including input and output.

| Admission and builder | Build seconds | Wall seconds |
| --- | ---: | ---: |
| Off | 0 | 4594.99 |
| Reuse | 12.300 | 4279.79 |
| Adaptive | 12.202 | 4297.34 |
| Size | 11.983 | 4379.82 |
| Reuse-CPU | 11.909 | 4366.91 |
| Single | 11.672 | 4268.29 |
| Pinned | 13.690 | 4293.57 |

* **Admission.** Reuse changed 52 decisions relative to a size cutoff. Expansions on bypassed grids fell from 13.40 to 4.54 million out of 24.46 billion. The [sensitivity analysis](measurements/v4/sensitivity.csv) assigns 2 ns per node. It estimates 579.35 ms of admission loss for Reuse versus 640.16 ms for Adaptive at 9 ns saved per expansion.
* **CUDA.** On the RTX 5080 the two copies account for 80.6% of the sum of median event intervals at 613,008 nodes and 256 threads per block. See the [930 trials](gpu_lab/v4/device.csv) and [stage medians](gpu_lab/v4/medians.csv).
* **Whole-route time.** Reuse finished 315.20 s ahead of Off and 11.50 s behind Single. The [paired contrasts](measurements/v4/contrasts.csv) do not isolate a repeatable benefit of GPU execution. The final DEF digests and reported iteration metrics agree across all 29 routes.

The manuscript is self-contained. Compile `paper/sigplan.tex` with pdfLaTeX twice. Replace the anonymous author and the repository URL before submission.

## Reproduce the numbers

Use Python 3.10 or later from the repository root. No third-party packages, GPU or network connection are needed for this step.

```bash
python3 analysis/reproduce.py
python3 analysis/v4.py
```

The first command extracts archived logs into a temporary directory, validates the 22 runs against the recorded digests, and writes nine CSV files under [measurements](measurements). A successful run ends with `PASS: 22 routes, 462 iterations, matching metrics and recorded DEF digests.` The archive holds recorded hashes, not the underlying DEF files.

The second checks the seven instrumented runs against the earlier routes and recomputes the event medians. It regenerates four CSVs under [measurements/v4](measurements/v4).

## Earlier experiments (blocks A through E)

A lookup benefits from every reuse of a grid. A builder pays or saves time only once per grid. The two decisions therefore have different payoffs. Warm CUDA construction on 28 prepacked grids was 2.48× as fast as the reference loop at the median with one caller. The full-stage ranking depended on the experiment.

| Mode | Forward (s) | Reverse (s) | Change in gap to Off (s) |
| --- | ---: | ---: | ---: |
| Off | 4439.75 | 4412.14 | 0 |
| Pageable CUDA | 4267.84 | 4646.64 | +406.41 |
| Two-pass CPU | 4234.45 | 4768.02 | +561.18 |
| Adaptive | 4301.67 | 4770.91 | +496.85 |
| Pinned CUDA | 4293.05 | 4746.89 | +481.45 |
| Single-pass CPU | 4397.96 | 4774.81 | +404.46 |

The two-pass CPU cache went from 205.30 s faster than Off to 355.88 s slower. Of that 561.18 s shift, 303 s came from repairs 1-3. Across all five cached modes, early repair accounts for 54-73% of the reversal. DRT CPU time rose with wall time. The logs cannot identify clock frequency, contention or extra work as the root cause. No cached mode beat Off on the two-run mean.

The same binary ran both orders. All 12 runs agree on violations at 210 progress checkpoints. Across 22 full routes, the 21 end-of-iteration measurements of wire length, via count and violations agree, as do the recorded final DEF hashes. The router's reports do not establish independent signoff.

[Phase clocks](measurements/phases.csv) / [Change in gaps](measurements/reversal.csv) / [Per-iteration clocks](measurements/clocks.csv)

## Source map

| Location | Contents |
| --- | --- |
| [gpu_lab/v4](gpu_lab/v4) | Admission and dispatch, instrumented build, replay, device benchmark and seven-mode driver |
| [gpu_lab/v3](gpu_lab/v3) | Earlier builder, emitted CUDA translation unit, incremental build script, smoke and six-mode driver |
| [integration](integration) | Patched OpenROAD grid sources showing where masks are constructed, invalidated and read |
| [gpu_lab](gpu_lab) | Original CPU and CUDA builders, patches, course build scripts, DEF microbenchmark and controls |
| [gpu_lab/study](gpu_lab/study) | Grid capture, concurrent replay and batch dispatch |
| [gpu_lab/lifetime](gpu_lab/lifetime) | Worker instrumentation, two fusion prototypes, lifetime analysis and earlier ten runs |
| [design](design) and [flow](flow) | Course RTL, selected preparation scripts and detailed-routing inputs |
| [profile_drt.sh](profile_drt.sh) | Baseline gprofng capture and reporting |
| [analysis](analysis) | Offline checks, table regeneration and manuscript URL helper |
| [measurements](measurements) | Raw records, per-grid timings, phase logs and aggregate CSVs |

## Provenance

The integration targets [OpenROAD revision b16bda7](https://github.com/The-OpenROAD-Project/OpenROAD/tree/b16bda7e82721d10566ff7e2b68f1ff0be9f9e38/src/drt). The design and baseline flow derive from [NutShellGPUbackend](https://gitee.com/gpuap/NutShellGPUbackend). See [notices](notices) for the upstream license texts. The reported measurements use the course checkpoint and a local runtime image. The repository does not bundle third-party toolchains, the PDK, binary images or large physical design outputs.

