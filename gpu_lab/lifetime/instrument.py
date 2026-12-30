"""Build an isolated OpenROAD probe in /result using an existing Ninja tree."""
import json
from pathlib import Path
import shlex
import subprocess

out = Path('/result')
commands = json.loads(Path('compile_commands.json').read_text())
objects = []
def command(name):
    return next(r for r in commands if r['file'].endswith('/'+name+'.cpp'))

def edit(src, key, replacement):
    if src.count(key) != 1:
        raise RuntimeError('source revision mismatch: '+key)
    return src.replace(key, replacement)

def read(file):
    return (out/file).read_text()

edge = Path(command('EdgeCache')['file']).read_text()
pack = edge[edge.index('edges::Bytes forward'):edge.index('const bool requireGpu')]
for name in ('FlexGridGraph','FlexDR','EdgeCache','FlexGridGraph_maze'):
    rec = command(name)
    original = Path(rec['file'])
    src = original.read_text()
    args = shlex.split(rec['command'])
    if name == 'FlexDR':
        src = edit(src, '    init(design);\n  }\n  high_resolution_clock::time_point t1',
                   '    lifetime::grid.iteration=getDRIter();\n'
                   '    lifetime::grid.x=routeBox_.xMin();\n'
                   '    lifetime::grid.y=routeBox_.yMin();\n'
                   '    init(design);\n  }\n  high_resolution_clock::time_point t1')
        tag = '    route_queue();\n  }\n  high_resolution_clock::time_point t2'
        src = edit(src, tag, tag.replace('route_queue();','route_queue();\n    lifetime::grid.complete();'))
        src = 'thread_local lifetime::Observation lifetime::grid;\n' + src
    if name == 'FlexGridGraph':
        begin = src.index('\n{', src.index('void FlexGridGraph::initEdges('))+2
        body = src[begin:src.index('\n}\n',begin)]
        assert body.count('addEdge(')==11
        init = src[src.index('  initEdges(\n'):src.index('  buildEdgeMasks();')]
        insert = read('fusion.inc').replace('@INIT_EDGES@',body.replace('addEdge(','replayAddEdge('))
        src = edit(src, init, insert.replace('@PACK@',pack).replace('@REAL_INIT@',init))
        src = '#include "DrtEdgeMasks.h"\n' + src
    if name == 'EdgeCache':
        src = edit(src, pack, 'const auto packStart=lifetime::Clock::now();\n'+pack+
                   'lifetime::grid.packed=lifetime::elapsed(packStart);\n  ')
        tag='edges::cpu(forward, nx, ny, edgeMasks_);'
        src = edit(src, tag, 'const auto cpuStart=lifetime::Clock::now();\n    '+tag+'\n'+
                   read('builders.inc').replace('@PACK@',pack))
    if name == 'FlexGridGraph_maze':
        tag='const bool cached = !edgeMasks_.empty();'
        src = edit(src,tag,tag+'\n'+read('query.inc'))
    target=str(out/name)
    Path(target+'.cpp').write_text('#include "Lifetime.h"\n'+src)
    args[args.index('-o')+1] = target+'.o'
    args[args.index('-c')+1] = target+'.cpp'
    print("Compiling",name,flush=True)
    subprocess.run(args+['-I'+str(original.parent)],check=True)
    objects.append(target+'.o')

link=shlex.split(subprocess.check_output(['ninja','-t','commands','src/openroad'],text=True).splitlines()[-1])
assert link[:3]==[':', '&&','/usr/bin/c++']
link=link[2:link.index('&&',3)]
link[link.index('-o')+1]='/result/probe'
print('Linking diagnostic binary',flush=True)
subprocess.run(link[:1]+objects+link[1:],check=True)

