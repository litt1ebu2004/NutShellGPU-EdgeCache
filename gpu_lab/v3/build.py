import json, shlex, subprocess
from pathlib import Path as P
out=P('/result')
cmds=json.loads(P('compile_commands.json').read_text())
def rec(name):
    return next(r for r in cmds if r['file'].endswith('/'+name+'.cpp'))
def change(src,a,b):
    assert src.count(a)==1,a
    return src.replace(a,b)

path=P(rec('DrtEdgeMasks')['file'])
h=(path.parent/'DrtEdgeMasks.h').read_text()
(out/'DrtEdgeMasks.h').write_text(h+'''
namespace drt::edges {
uint8_t* pinnedInput(std::size_t n);
void pinnedRun(unsigned n,unsigned nx,unsigned ny,Bytes& result);
}
''')
s=path.read_text()
s=change(s,'  ~Worker()',r'''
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
  ~Worker()''')
s=change(s,'      if (storage) cuMemFree(storage);','''      if(stream){cuStreamSynchronize(stream);cuStreamDestroy(stream);}
      if(host) cuMemFreeHost(host);
      if (storage) cuMemFree(storage);''')
s=change(s,'unsigned ny, Bytes& result)\n  {','unsigned ny, Bytes& result, unsigned pinnedCount=0)\n  {')
s=change(s,'unsigned count = forward.size();','unsigned count = pinnedCount ? pinnedCount : forward.size();')
s=change(s,'    check(cuMemcpyHtoD(storage, forward.data(), count));',r'''
    if(pinnedCount){
      check(cuMemcpyHtoDAsync(storage,host,count,stream));
      check(cuLaunchKernel(function,(count+255)/256,1,1,256,1,1,0,stream,args,nullptr));
      check(cuMemcpyDtoHAsync(host+hostCap,out,count,stream));
      check(cuStreamSynchronize(stream));
      std::memcpy(result.data(),host+hostCap,count);
      return;
    }
    check(cuMemcpyHtoD(storage, forward.data(), count));''')
s='#include <cstring>\n'+s+r'''
namespace drt::edges {
static thread_local Worker transfer;
uint8_t* pinnedInput(std::size_t n){return transfer.prepare(n);}
void pinnedRun(unsigned n,unsigned nx,unsigned ny,Bytes& result){
  transfer.run(Bytes{},nx,ny,result,n);
}
}
'''
(out/path.name).write_text(s)
objs=[]
for name in ['DrtEdgeMasks','EdgeCache']:
    r=rec(name)
    args=shlex.split(r['command'])
    obj='/result/'+name+'.o'
    args[args.index('-o')+1]=obj
    args[args.index('-c')+1]='/result/'+name+'.cpp'
    subprocess.run(args+['-I'+str(path.parent)],check=True)
    objs.append(obj)
link=shlex.split(subprocess.check_output(['ninja','-t','commands','src/openroad'],text=True).splitlines()[-1])
assert link[:3]==[':', '&&','/usr/bin/c++']
link=link[2:link.index('&&',3)]
link[link.index('-o')+1]='/result/openroad-v3'
subprocess.run(link[:1]+objs+link[1:],check=True)

