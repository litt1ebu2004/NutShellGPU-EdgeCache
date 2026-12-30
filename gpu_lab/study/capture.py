# Run inside the original build image, with /build read only.
import json, shlex, subprocess, pathlib
P=pathlib.Path
commands=json.loads(P('compile_commands.json').read_text())
objs=[]
for name in ['EdgeCache','FlexGridGraph_maze']:
    rec=next(r for r in commands if r['file'].endswith('/'+name+'.cpp'))
    original=P(rec['file'])
    args=shlex.split(rec['command'])
    src=original.read_text()
    if name=='EdgeCache':
        src='#include <atomic>\n#include <fstream>\n#include <chrono>\nthread_local int sample_id=-1;\n'+src
        src=src.replace('edges::Bytes forward', '''static std::atomic<int> next{0};
  sample_id=next++;
  const auto start=std::chrono::steady_clock::now();
  edges::Bytes forward''').replace('const bool requireGpu',r'''if (sample_id<256) {
    const auto ns=std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now()-start).count();
    std::ofstream file("/result/grid-"+std::to_string(sample_id)+".dat",std::ios::binary);
    unsigned dims[]={unsigned(nx),unsigned(ny),unsigned(nz)};
    file.write((char*)dims,sizeof(dims));
    file.write((char*)forward.data(),forward.size());
    std::ofstream("/result/pack-"+std::to_string(sample_id))<<ns;
  }
  const bool requireGpu''')
    else:
        src='#include <chrono>\n#include <fstream>\nextern thread_local int sample_id;\n'+src
        key='const bool cached = !edgeMasks_.empty();'
        assert src.count(key)==1
        src=src.replace(key,key+r'''
  if (cached && sample_id>=0 && sample_id<256) {
    static thread_local int last=-1;
    static thread_local std::vector<std::array<int,3>> trace;
    if(last!=sample_id){last=sample_id; trace.clear();}
    constexpr int count=8192;
    if(trace.size()<count){
      trace.push_back({x,y,z});
      if(trace.size()==count){
        using Clock=std::chrono::steady_clock;
        std::ofstream log("/result/trace-"+std::to_string(last));
        for (int k=0;k<12;++k){
          bool useMask=(k%4==1 || k%4==2);
          unsigned long long h=0;
          auto start=Clock::now();
          for(auto xyz:trace){
            auto a=xyz[0], b=xyz[1], c=xyz[2];
            auto bits=useMask?edgeMasks_[(c*yCoords_.size()+b)*xCoords_.size()+a]:0;
            for(auto d:frDirEnumAll){
              bool edge=useMask?(bits & (1u<<unsigned(d)))!=0:hasEdge(a,b,c,d);
              h=h*31+unsigned(edge);
            }
          }
          auto ns=std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now()-start).count();
          log<<useMask<<" "<<ns<<" "<<h<<"\n";
        }
      }
    }
  }''')
    target='/result/'+name
    P(target+'.cpp').write_text(src)
    args[args.index('-o')+1]=target+'.o'
    args[args.index('-c')+1]=target+'.cpp'
    subprocess.run(args+['-I'+str(original.parent)],check=True)
    objs.append(target+'.o')
link=shlex.split(subprocess.check_output(['ninja','-t','commands','src/openroad'],text=True).splitlines()[-1])
assert link[:3]==[':', '&&','/usr/bin/c++']
link=link[2:link.index('&&',3)]
link[link.index('-o')+1]='/result/probe'
subprocess.run(link[:1]+objs+link[1:],check=True)

