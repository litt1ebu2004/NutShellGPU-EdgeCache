// Included only by separately compiled diagnostic objects. No layout changes.
#pragma once
#include <array>
#include <atomic>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <stdexcept>
#include <string>
#include <vector>
#include <type_traits>
#include <cstdint>
namespace lifetime {
using Clock = std::chrono::steady_clock;
inline long long elapsed(Clock::time_point t) {
  return std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now()-t).count();
}
inline void check(bool ok, const char *why) {
  if (!ok) throw std::runtime_error(why);
}
struct Observation {
  int id=-1, iteration=-1, x=0, y=0, nx=0, ny=0, nz=0;
  const void *owner=nullptr;
  uint64_t q=0, miss=0;
  long long packed=0, cpu=0;
  std::string path(const char *prefix) const {
    return std::string("/result/data/")+prefix+std::to_string(id)+".csv";
  }
  void begin(int iter,int bx,int by) {
    static std::atomic<int> seq{0};
    check(id==-1,"nested worker");
    *this=Observation{};
    id=seq++;
    iteration=iter;
    x=bx; y=by;
    std::ofstream(path("start-"))<<iteration<<","<<x<<","<<y<<"\n";
  }
  void complete() {
    check(id>=0 && owner && nx>0 && packed>0 && cpu>0,"missing grid in worker");
    // Only completed workers appear as done-N.csv. Timeout may interrupt a worker.
    std::ofstream f(path("tmp-"));
    f<<"id,iteration,x,y,nx,ny,nz,cached,fallback,pack_ns,cpu_ns\n"
     <<id<<","<<iteration<<","<<x<<","<<y<<","<<nx<<","<<ny<<","<<nz
     <<","<<q<<","<<miss<<","<<packed<<","<<cpu<<"\n";
    f.close();
    check(f.good() && std::rename(path("tmp-").c_str(),path("done-").c_str())==0,
          "incomplete lifetime record");
    id=-1;
  }
};
extern thread_local Observation grid;
} // namespace lifetime

