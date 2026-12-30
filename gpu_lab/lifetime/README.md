Run the top-level analysis first to unpack the archived records into a temporary directory. For a persistent working copy, extract measurements/raw.zip at the repository root (it contains the gpu_lab directory).

# NutShellGPU cache experiments

The single-file Overleaf source and the separate PDF report one design, one checkpoint and one host. Replace the author block before submission. Compile the source twice with pdfLaTeX. Figures and references are embedded.

## Recompute the tables without routing

Run these commands from this folder with Python 3.10 or later. Only the standard library is used.

```
python check_runs.py
python summarize.py
```

The first command checks the recorded wall times, activation messages, recorded DEF hashes and end-of-iteration routing statistics. It regenerates stage_times.csv and iterations.csv. The original large DEF and ODB files are not in this package. The second command regenerates workers.csv and prints the sensitivity and fusion comparisons. The separate study/analyze.py script in the package reproduces the earlier 95-second capture and prepacked timing analysis.

## Full-stage observations

* runs/1 through 3 contain the original, CPU and CUDA logs and timings from the initial round. Files 4 through 6 cover the original, CUDA and CPU runs in that order. Files 7 through 9 cover cache off, CPU and CUDA with the same patched executable. File 10 is the later Auto run. The corresponding SHA-256 values are in runs/hashes.txt, in run order.
* auto/ contains the timing summary, input and binary identifiers, launch script used inside the container and unmodified log. The first three rows of the summary are historical controls. The size policy uses CUDA at 334,152 nodes and above, falling back to CPU on a CUDA error. Success messages occur once per host thread. They do not count individual GPU calls.
* Wall times include process startup, input loading and output. Per-iteration times use whole seconds reported by OpenROAD. The original binary and cache-off control differ in the order of edge and dynamic tests. Do not pool them into a single baseline.

## Instrumented worker sample

diagnose.sh is optional. It requires the matching WSL project, the existing OpenROAD Ninja build and runtime image, NVIDIA GPU support and the checkpoint. Run it from the WSL project root via bash /path/to/lifetime/diagnose.sh only if a new sample is needed. It mounts the project and build tree read-only, creates an isolated binary, and records a separate 190-second diagnostic sample. The timeout is deliberate. Its status 124 is expected and is unrelated to the successful full runs. To analyze a new sample pass its output folder to summarize.py. The sample size and worker IDs can vary with scheduling.

Each ID is local to one capture. A start record is created only when an actual grid is initialized. A done record is published atomically when the worker returns from routing, before cleanup. Empty skipped workers never instantiate a cache. All summaries exclude unfinished workers. The sample is drawn from iteration zero and overrepresents grids finishing within the time limit.

* done-N.csv records grid coordinates, dimensions, number of expansions with a valid cache, fallback expansions, host packing time and CPU mask construction time. Cached expansions count one lookup of six directions. B is the sum of the two observed times. Counters do not include trace replays.
* trace-N.csv records six timings per path at the first 8,192 cached expansions. The order alternates ABBA and BAAB by grid ID. Each measurement includes a checksum over six edge decisions per expansion. The same-grid model uses the difference of median times per expansion. Missing traces are excluded from that estimate and retained in the fixed-cost sensitivity test. Positive model savings are predictions, not measured full-stage improvements.
* init-N.csv compares initializing edges and then packing with accumulating packed flags during insertion. Both paths replay the grid's edge-initialization logic on reset nodes and fresh copies of its input maps. Initialization and packing are timed together. Map copying, node reset, verification and downstream mask construction are outside the timer. After warm-up we take four observations per path, with reversed starting order on alternating grids. The packed bytes must match on every replay and agree with a fresh pack of the live grid.
* build-N.csv compares warm construction from native nodes using CPU packing plus the CPU loop (0), CPU packing plus CUDA (1) and a single CPU pass (2). Each timed call constructs fresh host arrays. CUDA retains device capacity. Trial -1 is a warm-up. Trials 0 through 5 cover all six orders. Outputs must match the CPU reference byte for byte. Two routing threads can operate independently. There is no barrier forcing simultaneous CUDA calls.
* Both fusion tests use the first 32 grid IDs. Each paired difference is computed from per-grid medians. This diagnostic binary runs the normal CPU cache for routing. It does not use either experimental fusion path to make routing decisions.

