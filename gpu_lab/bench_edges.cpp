#include "DrtEdgeMasks.h"

#include <algorithm>
#include <chrono>
#include <fstream>
#include <iostream>
#include <random>
#include <stdexcept>

using drt::edges::Bytes;
using Clock = std::chrono::steady_clock;

// Independent oracle: scatter each positive edge to BOTH of its endpoints.
void verify(const Bytes& f, unsigned nx, unsigned ny, const Bytes& result)
{
  Bytes expected = f;
  for (size_t i = 0; i < f.size(); ++i) {
    if (f[i] & 16) expected.at(i + 1) |= 8;
    if (f[i] & 32) expected.at(i + nx) |= 4;
    if (f[i] & 64) expected.at(i + nx * ny) |= 2;
  }
  if (result != expected) throw std::runtime_error("direction mask mismatch");
}

template <typename Function>
double measure(Function run)
{
  const auto start = Clock::now();
  run();
  return std::chrono::duration<double, std::micro>(Clock::now() - start).count();
}

int main(int argc, char** argv)
{
  if (argc != 2) return 2;
  std::ifstream file(argv[1], std::ios::binary);
  uint32_t dims[3]{};
  file.read(reinterpret_cast<char*>(dims), sizeof(dims));
  const auto [nx, ny, nz] = dims;
  if (!file || !nx || !ny || !nz || uint64_t(nx) * ny > 100000000 / nz)
    throw std::runtime_error("invalid grid dimensions");
  Bytes f(nx * ny * nz), cpu, gpu;
  if (!file.read(reinterpret_cast<char*>(f.data()), f.size()))
    throw std::runtime_error("incomplete grid");
  const double cold = measure([&] { drt::edges::gpu(f, nx, ny, gpu); });
  verify(f, nx, ny, gpu);
  drt::edges::cpu(f, nx, ny, cpu);
  verify(f, nx, ny, cpu);

  // Exercise degenerate dimensions, layer changes, row boundaries and tails.
  std::mt19937 rng(17);
  for (auto w : {1, 2, 17, 256, 257}) {
    for (auto h : {1, 3, 32}) {
      Bytes test(w*h*4);
      for (int i = 0; i < w*h*4; ++i) {
        if (i%w+1 < w && rng()%2) test[i] |= 16;
        if ((i/w)%h+1 < h && rng()%2) test[i] |= 32;
        if (i/(w*h) < 3 && rng()%2) test[i] |= 64;
      }
      drt::edges::gpu(test, w, h, gpu);
      drt::edges::cpu(test, w, h, cpu);
      verify(test, w, h, gpu);
      verify(test, w, h, cpu);
    }
  }
  std::vector<double> host, device;
  for (int i = 0; i < 33; ++i) {
    auto timeCpu = [&] { drt::edges::cpu(f, nx, ny, cpu); };
    auto timeGpu = [&] { drt::edges::gpu(f, nx, ny, gpu); };
    if (i % 2) {
      host.push_back(measure(timeCpu));
      device.push_back(measure(timeGpu));
    } else {
      device.push_back(measure(timeGpu));
      host.push_back(measure(timeCpu));
    }
    if (cpu != gpu) throw std::runtime_error("replay mismatch");
  }
  std::sort(host.begin(), host.end());
  std::sort(device.begin(), device.end());
  std::cout << "nodes=" << f.size() << " mismatches=0 boundary_tests=15"
            << " cold_gpu_ms=" << cold/1000 << " cpu_us=" << host[16]
            << " gpu_roundtrip_us=" << device[16]
            << " cpu_over_gpu=" << host[16]/device[16] << '\n';
}
