#include <array>
#include <cassert>
#include <cstring>
#include <iostream>
#include "../arduino/HydroBoxNano/BootCounter.h"

struct Memory {
  std::array<uint8_t,96> bytes;
  int failAt=-1, writes=0;
  Memory() { bytes.fill(255); }
  uint8_t read(unsigned at) const { return bytes.at(at); }
  void update(unsigned at,uint8_t value) {
    if(writes++==failAt) throw 1;
    bytes.at(at)=value;
  }
};
int main() {
  Memory pristine;
  char id[17];
  assert(!hbnano::nextBoot(pristine,0,id)); assert(pristine.writes==0);
  assert(hbnano::nextBoot(pristine,0x1234abcd,id));
  assert(!std::strcmp(id,"1234abcd00000001"));
  for(int point=0;point<=13;++point) {
    Memory disk=pristine; disk.writes=0; disk.failAt=point;
    bool published=false;
    try { published=hbnano::nextBoot(disk,0x1234abcd,id); } catch(int) {}
    disk.failAt=-1;
    bool resumed=hbnano::nextBoot(disk,0x1234abcd,id);
    if(published) { assert(resumed); assert(!std::strcmp(id,"1234abcd00000003")); }
    else if(point==0) { assert(resumed); assert(!std::strcmp(id,"1234abcd00000002")); }
    else assert(!resumed); // Interrupted EEPROM write requires explicit reprovision.
  }
  Memory worn;
  for(unsigned i=1;i<=1000;++i) assert(hbnano::nextBoot(worn,0x1234abcd,id));
  assert(!std::strcmp(id,"1234abcd000003e8"));
  Memory corrupt; corrupt.bytes[0]=0;
  assert(!hbnano::nextBoot(corrupt,0x1234abcd,id));
  Memory rolledBack=pristine;
  assert(hbnano::nextBoot(rolledBack,0x1234abcd,id));
  rolledBack.bytes[12]=0; // Damaged latest marker with older valid record present.
  assert(!hbnano::nextBoot(rolledBack,0x1234abcd,id));
  // Partial first-ever record cannot silently reuse an uncertain boot counter.
  for(int point=1;point<=12;++point) {
    Memory disk; disk.failAt=point;
    try { hbnano::nextBoot(disk,0x1234abcd,id); } catch(int) {}
    disk.failAt=-1;
    assert(!hbnano::nextBoot(disk,0x1234abcd,id));
  }
  std::cout<<"BOOT_TESTS_OK: 14 power-cut positions, 1000 rotations, corrupt/blank/unprovisioned\n";
}
