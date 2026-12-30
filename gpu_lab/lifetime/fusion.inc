// Injected in FlexGridGraph::init just after initGrids. Run both versions
// on fresh copies of the SAME track maps. Some special access points mutate
// those maps, so sharing them between passes would change the next input.
auto& obs = lifetime::grid;
// An empty worker can return from init() before creating a grid.
obs.begin(obs.iteration,obs.x,obs.y);
lifetime::check(obs.id>=0 && !obs.owner, "unexpected grid initialization");
obs.owner=this;
getDim(obs.nx, obs.ny, obs.nz);
const auto packNative = [&]() {
  const auto nx=obs.nx, ny=obs.ny, nz=obs.nz;
  @PACK@
  return forward;
};
const auto replayInit = [&](auto& xMap,auto& yMap,const Rect& bbox,
                            auto fused,edges::Bytes& output){
  const auto replayAddEdge = [&](frMIdx a, frMIdx b, frMIdx c, frDirEnum d,
                        const Rect& box, bool init) {
    bool ok=addEdge(a,b,c,d,box,init);
    if constexpr (decltype(fused)::value) {
      if(ok) {
        correct(a,b,c,d);
        output[(size_t(c)*obs.ny+b)*obs.nx+a] |= uint8_t(1u<<unsigned(d));
      }
    }
    return ok;
  };
  @INIT_EDGES@
};
edges::Bytes expected;
if(obs.id<32) {
  std::ofstream log(obs.path("init-"));
  log<<"trial,fused,ns\n";
  const auto run=[&](auto fused,int k){
    auto xx=xMap, yy=yMap;
    std::fill(nodes_.begin(),nodes_.end(),Node());
    edges::Bytes forward;
    const auto t=lifetime::Clock::now();
    if constexpr(decltype(fused)::value) forward.resize(nodes_.size(),0);
    replayInit(xx,yy,routeBBox,fused,forward);
    if constexpr(!decltype(fused)::value) forward=packNative();
    auto ns=lifetime::elapsed(t);
    if(expected.empty()) expected=forward;
    lifetime::check(forward==expected,"fused forward flags differ");
    if(k>=0) log<<k<<","<<int(fused)<<","<<ns<<"\n";
  };
  run(std::false_type{},-2);
  run(std::true_type{},-1);
  for(int k=0;k<8;++k) {
    if(((k%4==1 || k%4==2) != bool(obs.id%2))) run(std::true_type{},k);
    else run(std::false_type{},k);
  }
  std::fill(nodes_.begin(),nodes_.end(),Node());
}
@REAL_INIT@
if(!expected.empty()) {
  lifetime::check(packNative()==expected,"native grid differs from replay");
}

