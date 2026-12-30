// All three timings include host packing, allocate fresh host arrays
// and keep the result alive until the timer stops. No forced concurrency.
lifetime::grid.cpu=lifetime::elapsed(cpuStart);
if(lifetime::grid.id<32) {
  std::ofstream report(lifetime::grid.path("build-"));
  report<<"trial,mode,ns\n";
  constexpr int order[][3]={{0,1,2},{2,1,0},{1,2,0},{0,2,1},{2,0,1},{1,0,2}};
  for(int trial=-1;trial<6;++trial) {
    for(int slot=0;slot<3;++slot) {
      const int mode=trial<0?slot:order[(trial+lifetime::grid.id)%6][slot];
      edges::Bytes out;
      const auto t=lifetime::Clock::now();
      if(mode==2) {
        // Direct CPU construction: each predecessor is already available
        // in the result and carries its three original positive bits.
        out.resize(nodes_.size());
        std::size_t i=0;
        const auto plane=std::size_t(nx)*ny;
        for(int z=0;z<nz;++z) {
          for(int y=0;y<ny;++y) {
            for(int x=0;x<nx;++x,++i) {
              const auto& node=nodes_[getIdx(x,y,z)];
              uint8_t mask=(node.hasEastEdge?edges::east:0)
                           |(node.hasNorthEdge?edges::north:0)
                           |(node.hasUpEdge?edges::up:0);
              if(x && (out[i-1]&edges::east)) mask|=edges::west;
              if(y && (out[i-nx]&edges::north)) mask|=edges::south;
              if(z && (out[i-plane]&edges::up)) mask|=edges::down;
              out[i]=mask;
            }
          }
        }
      } else {
        @PACK@
        if(mode==0) edges::cpu(forward,nx,ny,out);
        else edges::gpu(forward,nx,ny,out);
      }
      const auto ns=lifetime::elapsed(t);
      lifetime::check(out==edgeMasks_,"builder mask mismatch");
      report<<trial<<","<<mode<<","<<ns<<"\n";
    }
  }
}

