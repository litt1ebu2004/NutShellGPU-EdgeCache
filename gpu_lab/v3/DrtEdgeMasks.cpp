#include <cstring>
#include "DrtEdgeMasks.h"

#include <cuda.h>
#include <nvrtc.h>

#include <stdexcept>
#include <string>

namespace drt::edges {
namespace {
constexpr char kernel[] = R"cuda(
extern "C" __global__ void directions(const unsigned char* f, unsigned char* out,
                                     unsigned nx, unsigned plane, unsigned count)
{
  unsigned i = blockIdx.x * blockDim.x + threadIdx.x;
  if (i >= count) return;
  unsigned m = f[i];
  if (i % nx != 0)     m |= (f[i - 1]     & 16u) >> 1;
  if (i % plane >= nx) m |= (f[i - nx]    & 32u) >> 3;
  if (i >= plane)      m |= (f[i - plane] & 64u) >> 5;
  out[i] = m;
}
)cuda";

void check(CUresult rc)
{
  if (rc != CUDA_SUCCESS) {
    const char* error = nullptr;
    cuGetErrorString(rc, &error);
    throw std::runtime_error(error ? error : "DRT CUDA failure");
  }
}

void check(nvrtcResult rc)
{
  if (rc != NVRTC_SUCCESS) {
    throw std::runtime_error(nvrtcGetErrorString(rc));
  }
}

std::string compile()
{
  nvrtcProgram program{};
  check(nvrtcCreateProgram(&program, kernel, "directions.cu", 0, nullptr, nullptr));
  try {
    const char* opts[] = {"--gpu-architecture=compute_70"};
    check(nvrtcCompileProgram(program, 1, opts));
    std::size_t size;
    check(nvrtcGetPTXSize(program, &size));
    std::string ptx(size, '\0');
    check(nvrtcGetPTX(program, ptx.data()));
    nvrtcDestroyProgram(&program);
    return ptx;
  } catch (...) {
    nvrtcDestroyProgram(&program);
    throw;
  }
}

// A worker may be one of several OpenMP threads sharing the primary context.
// Restore any caller context and keep each thread's device buffers independent.
struct ScopedContext
{
  explicit ScopedContext(CUcontext ctx) { check(cuCtxPushCurrent(ctx)); }
  ~ScopedContext()
  {
    CUcontext old;
    cuCtxPopCurrent(&old);
  }
};

struct Worker
{
  CUdevice device{};
  CUcontext context{};
  CUmodule module{};
  CUfunction function{};
  CUdeviceptr storage{};
  std::size_t capacity = 0;


  CUstream stream{};
  uint8_t* host=nullptr;
  std::size_t hostCap=0;
  uint8_t* prepare(size_t n) {
    if(hostCap>=n) return host;
    if(!context){
      check(cuInit(0));
      check(cuDeviceGet(&device,0));
      check(cuDevicePrimaryCtxRetain(&context,device));
    }
    ScopedContext scope(context);
    if(!stream) check(cuStreamCreate(&stream,CU_STREAM_NON_BLOCKING));
    if(host) check(cuMemFreeHost(host));
    host=nullptr;
    hostCap=0;
    size_t cap=(n+65535)/65536*65536;
    void* p=nullptr;
    check(cuMemAllocHost(&p,2*cap));
    host=static_cast<uint8_t*>(p);
    hostCap=cap;
    return host;
  }
  ~Worker()
  {
    if (context && cuCtxPushCurrent(context) == CUDA_SUCCESS) {
      if(stream){cuStreamSynchronize(stream);cuStreamDestroy(stream);}
      if(host) cuMemFreeHost(host);
      if (storage) cuMemFree(storage);
      if (module) cuModuleUnload(module);
      CUcontext old;
      cuCtxPopCurrent(&old);
      cuDevicePrimaryCtxRelease(device);
    }
  }

  void run(const Bytes& forward, unsigned nx, unsigned ny, Bytes& result, unsigned pinnedCount=0)
  {
    if (!context) {
      check(cuInit(0));
      check(cuDeviceGet(&device, 0));
      check(cuDevicePrimaryCtxRetain(&context, device));
    }
    ScopedContext scope(context);
    if (!module) {
      static const auto ptx = compile();
      check(cuModuleLoadData(&module, ptx.data()));
      check(cuModuleGetFunction(&function, module, "directions"));
    }
    unsigned count = pinnedCount ? pinnedCount : forward.size();
    unsigned plane = nx * ny;
    if (capacity < count) {
      if (storage) check(cuMemFree(storage));
      storage = 0;
      capacity = 0;
      check(cuMemAlloc(&storage, 2ULL * count));
      capacity = count;
    }
    result.resize(count);
    CUdeviceptr out = storage + capacity;
    void* args[] = {&storage, &out, &nx, &plane, &count};

    if(pinnedCount){
      check(cuMemcpyHtoDAsync(storage,host,count,stream));
      check(cuLaunchKernel(function,(count+255)/256,1,1,256,1,1,0,stream,args,nullptr));
      check(cuMemcpyDtoHAsync(host+hostCap,out,count,stream));
      check(cuStreamSynchronize(stream));
      std::memcpy(result.data(),host+hostCap,count);
      return;
    }
    check(cuMemcpyHtoD(storage, forward.data(), count));
    check(cuLaunchKernel(function, (count + 255) / 256, 1, 1, 256, 1, 1,
                         0, nullptr, args, nullptr));
    check(cuMemcpyDtoH(result.data(), out, count));
  }
};
}  // namespace

void gpu(const Bytes& forward, int nx, int ny, Bytes& result)
{
  if (forward.empty()) {
    result.clear();
    return;
  }
  thread_local Worker worker;
  worker.run(forward, nx, ny, result);
}
}  // namespace drt::edges

namespace drt::edges {
static thread_local Worker transfer;
uint8_t* pinnedInput(std::size_t n){return transfer.prepare(n);}
void pinnedRun(unsigned n,unsigned nx,unsigned ny,Bytes& result){
  transfer.run(Bytes{},nx,ny,result,n);
}
}
