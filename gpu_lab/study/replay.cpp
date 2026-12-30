// Reuse the exact production kernel, controller and CPU builder.
#include "DrtEdgeMasks.cpp"
#include <iostream>
#include <fstream>
#include <thread>
#include <chrono>
#include <algorithm>
#include <pthread.h>
#include <random>
using namespace drt::edges;
using Clock=std::chrono::steady_clock;
pthread_barrier_t gate;
void run(int tid,int argc,char** argv){
  Worker w;
  std::string path="trial-"+std::string(argv[1])+"-"+std::to_string(tid)+".csv";
  std::ofstream log(path);
  log<<"grid,block,method,reps,us\n";
  for(int a=3;a<argc;++a){
    std::ifstream file(argv[a],std::ios::binary);
    unsigned dims[3];
    file.read((char*)dims,12);
    unsigned nx=dims[0],ny=dims[1],plane=nx*ny,count=plane*dims[2];
    Bytes f(count),out,ref;
    if(!file.read((char*)f.data(),count)) throw std::runtime_error("short grid");
    cpu(f,nx,ny,ref);
    auto t=Clock::now();
    w.run(f,nx,ny,out);
    if(a==3) log<<argv[a]<<",-1,cold,1,"<<std::chrono::duration<double,std::micro>(Clock::now()-t).count()<<"\n";
    if(out!=ref) throw std::runtime_error("warmup mismatch");
    ScopedContext ctx(w.context);
    CUdeviceptr dst=w.storage+w.capacity;
    void* params[]={&w.storage,&dst,&nx,&plane,&count};
    int reps=std::clamp(2000000/int(count),2,32);
    std::mt19937 rng(4321+std::stoi(argv[1])*43+a);
    std::vector<int> methods={0,1,2,3};
    const char* names[]={"cpu","gpu","copy","resident"};
    for(int b=0;b<9;++b){
      std::shuffle(methods.begin(),methods.end(),rng);
      for(auto method:methods){
        pthread_barrier_wait(&gate);
        auto start=Clock::now();
        for(int k=0;k<reps;++k){
          if(method==0) cpu(f,nx,ny,out);
          if(method==1) w.run(f,nx,ny,out);
          if(method==2){
            check(cuMemcpyHtoD(w.storage,f.data(),count));
            check(cuMemcpyDtoH(out.data(),dst,count));
          }
          if(method==3){
            check(cuLaunchKernel(w.function,(count+255)/256,1,1,256,1,1,0,nullptr,params,nullptr));
            check(cuStreamSynchronize(nullptr));
          }
        }
        double us=std::chrono::duration<double,std::micro>(Clock::now()-start).count()/reps;
        pthread_barrier_wait(&gate);
        if(method==3) check(cuMemcpyDtoH(out.data(),dst,count));
        if(out!=ref) throw std::runtime_error("mismatch");
        log<<argv[a]<<","<<b<<","<<names[method]<<","<<reps<<","<<us<<"\n";
      }
    }
  }
}
int main(int argc,char**argv){
  int n=std::stoi(argv[2]);
  pthread_barrier_init(&gate,nullptr,n);
  std::vector<std::thread> workers;
  for(int i=0;i<n;i++)workers.emplace_back(run,i,argc,argv);
  for(auto& t:workers)t.join();
  pthread_barrier_destroy(&gate);
}
