#pragma once
#include <string>
#include <cstddef>

struct Policy {
  struct Bin {
    double density=-1, cost[2]={2.,2.};
    unsigned calls=0;
  } bins[5];
  Bin* b=nullptr;
  size_t n=0;
  unsigned long long q=0;
  double predicted=0, build=0;
  int action=0;
  bool explore=false;
  void finish(){
    if(!n) return;
    double d=double(q)/n;
    b->density=b->density<0 ? d : .75*b->density+.25*d;
    if(action){
      auto& c=b->cost[action-1];
      c=.75*c+.25*build/n;
    }
    n=0;
  }
  int choose(const std::string& mode,size_t nodes,double delta=9){
    n=nodes; q=0; build=0; explore=false;
    b=&bins[(n>=334152)+(n>=600000)+(n>=1200000)+(n>=2000000)];
    predicted=n*(b->density<0 ? (n<334152?.1:1.) : b->density);
    if(mode=="off") return action=0;
    if(mode=="single") return action=1;
    if(mode=="pinned") return action=2;
    bool reuse=mode=="reuse" || mode=="reuse_cpu";
    // Gate on predicted CPU build cost. Only admitted jobs explore CUDA.
    if(reuse ? predicted*delta<=n*b->cost[0] : n<334152) return action=0;
    if(mode=="size" || mode=="reuse_cpu") return action=1;
    auto k=b->calls++;
    explore=k<6 || k%32>=30;
    return action=explore ? 1+k%2 : 1+(b->cost[1]<.97*b->cost[0]);
  }
};
