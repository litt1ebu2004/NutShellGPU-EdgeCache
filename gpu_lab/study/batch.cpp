// Two workers process disjoint grids, without a per-grid barrier.
#include "DrtEdgeMasks.h"
#include <algorithm>
#include <array>
#include <barrier>
#include <chrono>
#include <fstream>
#include <iostream>
#include <thread>
#include <vector>
#include <stdexcept>
using namespace drt::edges;
using Clock=std::chrono::steady_clock;
struct Grid { unsigned x,y,z; Bytes f,expected; };
std::vector<Grid> g(28);
std::barrier syncpoint(3);
constexpr int order[][3]={{0,1,2},{2,1,0},{1,2,0},{0,2,1},{2,0,1},{1,0,2}};
void worker(int id){
  Bytes out;
  for(int i=id;i<28;i+=2){
    auto& a=g[i];
    gpu(a.f,a.x,a.y,out);
    if(out!=a.expected)throw std::runtime_error("bad GPU mask");
  }
  syncpoint.arrive_and_wait();
  for(int r=0;r<30;r++)for(int mode:order[r%6]){
    syncpoint.arrive_and_wait();
    for(int i=id;i<28;i+=2){
      auto& a=g[i];
      if(mode==1 || (mode==2 && a.f.size()>=334152)) gpu(a.f,a.x,a.y,out);
      else cpu(a.f,a.x,a.y,out);
    }
    syncpoint.arrive_and_wait();
  }
}
int main(){
  for(int i=0;i<28;i++){
    auto& a=g[i];
    std::ifstream f("grid-"+std::to_string(i)+".dat",std::ios::binary);
    unsigned dims[3];
    if(!f.read((char*)dims,12))return 1;
    a.x=dims[0];a.y=dims[1];a.z=dims[2];
    a.f.resize(size_t(a.x)*a.y*a.z);
    if(!f.read((char*)a.f.data(),a.f.size()))return 1;
    cpu(a.f,a.x,a.y,a.expected);
  }
  std::thread one(worker,0),two(worker,1);
  syncpoint.arrive_and_wait();
  std::cout<<"round,mode,ms\n";
  for(int r=0;r<30;r++)for(int mode:order[r%6]){
    auto t=Clock::now();
    syncpoint.arrive_and_wait();
    syncpoint.arrive_and_wait();
    double ms=std::chrono::duration<double,std::milli>(Clock::now()-t).count();
    std::cout<<r<<","<<std::array{"cpu","gpu","auto"}[mode]<<","<<ms<<"\n";
  }
  one.join();two.join();
}
