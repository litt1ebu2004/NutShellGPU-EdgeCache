from pathlib import Path
import sys
src=Path(__file__).resolve().parent
v=src.parent/'v3'
out=Path(sys.argv[1])
def edit(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b)
s=(v/'EdgeCache.cpp').read_text()
s=s[:s.index('struct Bin')] + '''thread_local Policy policy;
}
void endPolicy(){
  if(!policy.n) return;
  std::fprintf(stderr,"[grid] %zu %.2f %llu %d %d %.0f\\n",policy.n,policy.predicted,policy.q,policy.action,int(policy.explore),policy.build);
  policy.finish();
}
void beginPolicy(){endPolicy();}
void countExpansion(){if(policy.n) ++policy.q;}
''' + s[s.index('void FlexGridGraph::build'):]
s=s[:s.index('  const bool adaptive')] + '''  endPolicy();
  const bool verify=mode=="check";
  int action=policy.choose(verify?"pinned":mode,n);
  if(!action)return;
  bool gpu=action==2;
  frMIdx nx,ny,nz;
  getDim(nx,ny,nz);
''' + s[s.index('  const auto start'):]
s=s[:s.index('  if(mode=="single"')] + '''  if(!gpu) onepass(edgeMasks_);
  else {
    auto ptr=edges::pinnedInput(n);
    size_t i=0;
    for(int z=0;z<nz;++z) for(int y=0;y<ny;++y) for(int x=0;x<nx;++x)
      ptr[i++]=flags(x,y,z);
    edges::pinnedRun(n,nx,ny,edgeMasks_);
  }
  policy.build=std::chrono::duration<double,std::nano>(Clock::now()-start).count();
''' +s[s.index('  if(verify)'):]
(out/'EdgeCache.cpp').write_text('#include "Policy.h"\n'+s)
(out/'Policy.h').write_bytes((src/'Policy.h').read_bytes())
s=(v/'build.py').read_text()
s=edit(s,"for name in ['DrtEdgeMasks','EdgeCache']:",r'''for name in ['DrtEdgeMasks','EdgeCache','FlexDR','FlexGridGraph_maze']:''')
s=edit(s,"    args=shlex.split(r['command'])",r'''    if name.startswith('Flex'):
        code=P(r['file']).read_text()
        if name=='FlexDR':
            key='    route_queue();\n  }\n  high_resolution_clock::time_point t2'
            code=change(code,key,key.replace('route_queue();','route_queue(); drt::endPolicy();'))
        else:
            key='const bool cached = !edgeMasks_.empty();'
            code=change(code,key,'drt::countExpansion(); '+key)
        (out/(name+'.cpp')).write_text('namespace drt {void endPolicy(); void countExpansion();}\n'+code)
    args=shlex.split(r['command'])''')
s=s.replace("args+['-I'+str(path.parent)]","args+['-I'+str(P(r['file']).parent)]").replace('openroad-v3','openroad-v4')
(out/'build.py').write_text(s)
(out/'cache_smoke.tcl').write_bytes((v/'cache_smoke.tcl').read_bytes())
