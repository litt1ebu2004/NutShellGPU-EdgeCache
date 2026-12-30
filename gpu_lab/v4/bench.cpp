#include "../v3/DrtEdgeMasks.cpp"
#include <cstdio>
#include <algorithm>
#include <random>
int main(){
 using namespace drt::edges;
 std::mt19937 gen(42);
 puts("nodes,block,trial,h2d_us,kernel_us,d2h_us,logical_GBs,theoretical_occupancy");
 unsigned nx,ny,nz;
 while(scanf("%u %u %u",&nx,&ny,&nz)==3){
   unsigned plane=nx*ny,n=plane*nz;
   Bytes f(n),ref;
   for(auto& x:f)x=gen()&112;
   cpu(f,nx,ny,ref);
   memcpy(pinnedInput(n),f.data(),n);
   Bytes tmp;
   pinnedRun(n,nx,ny,tmp);
   if(tmp!=ref)return 2;
   ScopedContext scope(transfer.context);
   auto s=transfer.stream;
   auto in=transfer.storage,out=in+transfer.capacity;
   void* args[]={&in,&out,&nx,&plane,&n};
   CUevent e[4];
   for(auto& a:e)check(cuEventCreate(&a,0));
   int limit;
   check(cuDeviceGetAttribute(&limit,CU_DEVICE_ATTRIBUTE_MAX_THREADS_PER_MULTIPROCESSOR,transfer.device));
   int blocks[]={32,64,128,256,512,1024};
   for(int t=-3;t<31;t++){
    std::shuffle(blocks,blocks+6,gen);
    for(int b:blocks){
      int active;
      check(cuOccupancyMaxActiveBlocksPerMultiprocessor(&active,transfer.function,b,0));
      if(!active)continue;
      auto dst=transfer.host+transfer.hostCap;
      check(cuMemsetD8Async(out,255,n,s));
      check(cuEventRecord(e[0],s));
      check(cuMemcpyHtoDAsync(in,transfer.host,n,s));
      check(cuEventRecord(e[1],s));
      check(cuLaunchKernel(transfer.function,(n+b-1)/b,1,1,b,1,1,0,s,args,nullptr));
      check(cuEventRecord(e[2],s));
      check(cuMemcpyDtoHAsync(dst,out,n,s));
      check(cuEventRecord(e[3],s));
      check(cuEventSynchronize(e[3]));
      if(memcmp(dst,ref.data(),n))return 3;
      float ms[3];
      for(int j=0;j<3;j++)check(cuEventElapsedTime(ms+j,e[j],e[j+1]));
      if(t>=0)printf("%u,%d,%d,%f,%f,%f,%f,%f\n",n,b,t,ms[0]*1000,ms[1]*1000,ms[2]*1000,(5.*n-ny*nz-nx*nz-plane)/ms[1]/1e6,double(active*b)/limit);
    }
   }
   for(auto a:e)check(cuEventDestroy(a));
 }
}
