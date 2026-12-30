#include "dr/FlexGridGraph.h"
#include "DrtEdgeMasks.h"
#include <chrono>
#include <cstdlib>
#include <cstdio>
#include <string>
#include <stdexcept>
#include <algorithm>

namespace drt {
namespace {
using Clock = std::chrono::steady_clock;
struct Bin {
  unsigned calls=0;
  double cost[2]={};
  bool choose() {
    unsigned k=calls++;
    // Six exploratory builds per size class, then periodically recheck.
    if(k<6) return k%2;
    if(k%32==30) return false;
    if(k%32==31) return true;
    return cost[1]<cost[0]*0.97;
  }
  void record(bool gpu,double ns) {
    auto& c=cost[gpu];
    c=c ? 0.75*c+0.25*ns : ns;
  }
};
struct Stats {
  unsigned long long skip=0,cpu=0,gpu=0;
  double ns=0;
  Bin bins[4];
  ~Stats(){
    if(skip+cpu+gpu) std::fprintf(stderr,"[policy] direct=%llu cpu=%llu gpu=%llu build_ms=%.3f\n",
                                 skip,cpu,gpu,ns/1e6);
  }
};
thread_local Stats stats;
}
void FlexGridGraph::buildEdgeMasks()
{
  static const std::string mode=[]{
    const char* p=std::getenv("DRT_EDGE_MODE");
    return std::string(p?p:"off");
  }();
  const size_t n=nodes_.size();
  edgeMasks_.clear();
  if(!n) return;
  const bool adaptive=mode=="adaptive";
  const bool verify=mode=="check";
  if(mode=="off" || (adaptive && n<334152)){
    ++stats.skip;
    return;
  }
  frMIdx nx,ny,nz;
  getDim(nx,ny,nz);
  auto& bin=stats.bins[(n>=600000)+(n>=1200000)+(n>=2000000)];
  bool gpu=adaptive ? bin.choose() : mode=="pinned" || mode=="gpu" || verify;
  const auto start=Clock::now();
  const auto flags=[&](int x,int y,int z)->uint8_t{
    const auto& a=nodes_[getIdx(x,y,z)];
    return (a.hasEastEdge?edges::east:0)|(a.hasNorthEdge?edges::north:0)
           |(a.hasUpEdge?edges::up:0);
  };
  auto onepass=[&](edges::Bytes& out){
    out.resize(n);
    const size_t plane=size_t(nx)*ny;
    size_t i=0;
    for(int z=0;z<nz;++z) for(int y=0;y<ny;++y) for(int x=0;x<nx;++x,++i){
      auto m=flags(x,y,z);
      if(x && (out[i-1]&edges::east)) m|=edges::west;
      if(y && (out[i-nx]&edges::north)) m|=edges::south;
      if(z && (out[i-plane]&edges::up)) m|=edges::down;
      out[i]=m;
    }
  };
  if(mode=="single" || (adaptive && !gpu)) onepass(edgeMasks_);
  else {
    const bool fast=adaptive || mode=="pinned" || verify;
    if(!fast && mode!="cpu" && mode!="gpu") throw std::invalid_argument("Bad DRT_EDGE_MODE");
    edges::Bytes f;
    if(!fast) f.resize(n);
    uint8_t* ptr=fast?edges::pinnedInput(n):f.data();
    size_t i=0;
    for(int z=0;z<nz;++z) for(int y=0;y<ny;++y) for(int x=0;x<nx;++x)
      ptr[i++]=flags(x,y,z);
    if(fast) edges::pinnedRun(n,nx,ny,edgeMasks_);
    else if(gpu) edges::gpu(f,nx,ny,edgeMasks_);
    else edges::cpu(f,nx,ny,edgeMasks_);
  }
  const double ns=std::chrono::duration<double,std::nano>(Clock::now()-start).count();
  stats.ns+=ns;
  if(gpu){
    if(!stats.gpu++) std::fprintf(stderr,"[DRT] CUDA edge masks active, nodes=%zu\n",n);
  } else ++stats.cpu;
  // Exclude each thread's cold CUDA setup from steady-state estimates.
  if(adaptive && (!gpu || stats.gpu>1)) bin.record(gpu,ns/n);
  if(verify){
    edges::Bytes ref;
    onepass(ref);
    if(ref!=edgeMasks_) throw std::runtime_error("single vs pinned mismatch");
    size_t i=0;
    for(int z=0;z<nz;++z) for(int y=0;y<ny;++y) for(int x=0;x<nx;++x,++i)
      for(auto dir:frDirEnumAll)
        if(bool(ref[i]&(1u<<unsigned(dir)))!=hasEdge(x,y,z,dir))
          throw std::runtime_error("cache vs hasEdge mismatch");
    std::fprintf(stderr,"[DRT] bit check passed\n");
  }
}
} // namespace drt
