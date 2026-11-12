#include <iostream>
#include <string>
#include <cstdlib>
#include "../arduino/HydroBoxNano/NanoRuntime.h"
struct FakeHardware: hbnano::Hardware {
  bool fail=false;
  unsigned writes=0;
  bool apply(uint8_t key,bool value) override {
    (void)key; (void)value; ++writes; return !fail;
  }
  hbnano::Sample sample(uint8_t key) override {
    if(key==0) return {true,false,0};
    if(key==2) return {true,false,-225500};
    return {false,false,0};
  }
};
int main(int argc,char**) {
  FakeHardware hal;
  uint32_t limits[6]={5000,5000,5000,5000,5000,5000};
  hbnano::Config config={"0123456789abcdef",limits,15000};
  if(argc>1) hal.fail=true;
  hbnano::Runtime runtime(config,hal); runtime.begin();
  uint32_t now=0;
  for(std::string line;std::getline(std::cin,line);) {
    // Host-only scheduling barrier for testing an input concurrent with expiry.
    if(line.size()&&line[0]=='+') {
      now=static_cast<uint32_t>(std::strtoul(line.c_str()+1,nullptr,10));
      std::cout<<"#DONE "<<hal.writes<<"\n"<<std::flush; continue;
    }
    if(line=="!fault") hal.fail=true;
    else if(line.size()&&line[0]=='@') now=static_cast<uint32_t>(std::strtoul(line.c_str()+1,nullptr,10));
    else { for(char c:line) runtime.byte(c); runtime.byte('\n'); }
    for(unsigned i=0;i<700;++i) {
      runtime.poll(now);
      while(runtime.outputReady()) std::cout<<runtime.output();
    }
    std::cout<<"#DONE "<<hal.writes<<"\n"<<std::flush;
  }
}
