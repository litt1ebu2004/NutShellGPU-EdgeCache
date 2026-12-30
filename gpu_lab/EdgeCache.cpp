#include "dr/FlexGridGraph.h"

#include <cstdlib>
#include <iostream>
#include <stdexcept>
#include <string>

#include "DrtEdgeMasks.h"

namespace drt {
// Build once per worker topology, never per net.
void FlexGridGraph::buildEdgeMasks()
{
  static const std::string mode = [] {
    const char* env = std::getenv("DRT_EDGE_MODE");
    return std::string(env ? env : "off");
  }();
  if (mode == "off" || nodes_.empty()) {
    return;
  }
  if (mode != "cpu" && mode != "gpu" && mode != "auto" && mode != "verify") {
    throw std::invalid_argument("DRT_EDGE_MODE: use off, cpu, gpu, auto or verify");
  }
  frMIdx nx, ny, nz;
  getDim(nx, ny, nz);
  // getIdx uses a different memory order on vertical routing layers.
  edges::Bytes forward(nodes_.size());
  std::size_t index = 0;
  for (int z = 0; z < nz; ++z) {
    for (int y = 0; y < ny; ++y) {
      for (int x = 0; x < nx; ++x) {
        const auto& node = nodes_[getIdx(x, y, z)];
        forward[index++] = (node.hasEastEdge ? edges::east : 0)
                           | (node.hasNorthEdge ? edges::north : 0)
                           | (node.hasUpEdge ? edges::up : 0);
      }
    }
  }
  const bool requireGpu = mode == "gpu" || mode == "verify";
  bool onGpu = false;
#ifdef DRT_CUDA_EDGES
  // Provisional threshold from DEF window replay, tunable after H20 profiling.
  static thread_local bool available = true;
  constexpr std::size_t minGpuNodes = 334152;
  if (requireGpu || (mode == "auto" && available && forward.size() >= minGpuNodes)) {
    try {
      edges::gpu(forward, nx, ny, edgeMasks_);
      onGpu = true;
      static thread_local bool logged = false;
      if (!logged) {
        std::cerr << "[DRT] CUDA edge masks active, nodes=" << forward.size() << '\n';
        logged = true;
      }
    } catch (const std::exception& error) {
      if (requireGpu) {
        throw;
      }
      available = false;
      std::cerr << "[DRT] CUDA unavailable, using CPU masks: " << error.what()
                << '\n';
    }
  }
#else
  if (requireGpu) {
    throw std::runtime_error("Rebuild with -DDRT_CUDA_EDGES=ON");
  }
#endif
  if (!onGpu) {
    edges::cpu(forward, nx, ny, edgeMasks_);
  }
  if (mode == "verify") {
    index = 0;
    for (int z = 0; z < nz; ++z) {
      for (int y = 0; y < ny; ++y) {
        for (int x = 0; x < nx; ++x) {
          for (const auto dir : frDirEnumAll) {
            const bool cached = edgeMasks_[index] & (1u << unsigned(dir));
            if (cached != hasEdge(x, y, z, dir)) {
              throw std::runtime_error("DRT CUDA topology differs from hasEdge");
            }
          }
          ++index;
        }
      }
    }
  }
}
}  // namespace drt
