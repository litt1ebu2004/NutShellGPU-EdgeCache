auto& probe=lifetime::grid;
lifetime::check(probe.id>=0 && probe.owner==this,"worker/thread mismatch");
if(cached) ++probe.q;
else ++probe.miss;
// Measure the first 8192 cached expansions on this very grid.
// The following replays do not re-enter expandWavefront.
if(cached && probe.q<=8192) {
  static thread_local std::array<std::array<int,3>,8192> trace;
  trace[probe.q-1]={x,y,z};
  if(probe.q==8192) {
    std::ofstream log(probe.path("trace-"));
    log<<"trial,cached,ns,checksum\n";
    unsigned long long first=0;
    for(int k=0;k<12;++k){
      const bool useMask=(k%4==1 || k%4==2) != bool(probe.id%2);
      unsigned long long h=0;
      auto start=lifetime::Clock::now();
      for(auto xyz:trace){
        auto a=xyz[0], b=xyz[1], c=xyz[2];
        auto bits=useMask?edgeMasks_[(c*yCoords_.size()+b)*xCoords_.size()+a]:0;
        for(auto d:frDirEnumAll){
          bool edge=useMask?(bits & (1u<<unsigned(d)))!=0:hasEdge(a,b,c,d);
          h=h*31+unsigned(edge);
        }
      }
      auto ns=lifetime::elapsed(start);
      if(!k) first=h;
      lifetime::check(first==h,"lookup checksum mismatch");
      log<<k<<","<<useMask<<","<<ns<<","<<h<<"\n";
    }
  }
}
