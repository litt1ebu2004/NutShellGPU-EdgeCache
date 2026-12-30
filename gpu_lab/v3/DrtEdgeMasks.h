#pragma once

#include <cstddef>
#include <cstdint>
#include <vector>

namespace drt::edges {

// Bits match frDirEnum, so iterating D,S,W,E,N,U keeps the router's tie order.
constexpr uint8_t down = 2, south = 4, west = 8, east = 16, north = 32, up = 64;
using Bytes = std::vector<uint8_t>;

// Input and output use x + nx * (y + ny * z), regardless of layer direction.
// The input carries only positive edges. All dynamic DRC costs stay on the CPU.
inline void cpu(const Bytes& forward, int nx, int ny, Bytes& result)
{
  result.resize(forward.size());
  const std::size_t plane = std::size_t(nx) * ny;
  for (std::size_t base = 0; base < forward.size(); base += plane) {
    for (int y = 0; y < ny; ++y) {
      const auto row = base + std::size_t(y) * nx;
      for (int x = 0; x < nx; ++x) {
        const auto i = row + x;
        uint8_t mask = forward[i];
        if (x && (forward[i - 1] & east)) {
          mask |= west;
        }
        if (y && (forward[i - nx] & north)) {
          mask |= south;
        }
        if (base && (forward[i - plane] & up)) {
          mask |= down;
        }
        result[i] = mask;
      }
    }
  }
}

void gpu(const Bytes& forward, int nx, int ny, Bytes& result);
}  // namespace drt::edges

namespace drt::edges {
uint8_t* pinnedInput(std::size_t n);
void pinnedRun(unsigned n,unsigned nx,unsigned ny,Bytes& result);
}
