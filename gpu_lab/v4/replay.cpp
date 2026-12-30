#include "Policy.h"
#include <iostream>
#include <algorithm>
#include <vector>
#include <iomanip>
struct Row { size_t n,q; double c,g; };
int main(){
  std::vector<Row> rows;
  Row r;
  while(std::cin>>r.n>>r.q>>r.c>>r.g) rows.push_back(r);
  if(rows.empty()) return 1;
  std::cout<<"delta_ns,mode,grids,direct,cpu,gpu,explore,correct,build_ms,net_saved_ms,regret_ms\n"<<std::fixed<<std::setprecision(5);
  for(double delta:{4.5,9.,18.})
    for(std::string m:{"off","single","pinned","size","adaptive","reuse_cpu","reuse","oracle"}){
      Policy p;
      double gain=0,regret=0,build=0;
      int count[3]={},correct=0,explore=0;
      for(auto x:rows){
        int a=p.choose(m,x.n,delta);
        double t[]={0,x.c-delta*x.q,x.g-delta*x.q};
        int best=std::min_element(t,t+3)-t;
        if(m=="oracle"){p.action=a=best;p.explore=false;}
        p.q=x.q; p.build=a==0?0:a==1?x.c:x.g;
        build+=p.build; gain-=t[a]; regret+=t[a]-t[best];
        ++count[a]; correct+=a==best; explore+=p.explore;
        p.finish();
      }
      std::cout<<delta<<','<<(m=="pinned"?"pageable":m)<<','<<rows.size()<<','<<count[0]<<','<<count[1]<<','<<count[2]<<','<<explore<<','<<correct<<','<<build/1e6<<','<<gain/1e6<<','<<regret/1e6<<'\n';
    }
}
