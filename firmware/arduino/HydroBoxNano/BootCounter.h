#pragma once
#include <stdint.h>
#include "NanoRuntime.h"

namespace hbnano {
// EEPROM bytes0..95 reserved. Commit marker written last; no random boot IDs.
// Storage must implement read(address) and update(address,value).
template<class Storage> bool nextBoot(Storage& storage,uint32_t nameSpace,char* id) {
  if(!nameSpace) return false;
  uint32_t highest=0; int8_t latest=-1; bool blank=true;
  for(uint8_t slot=0;slot<8;++slot) {
    uint8_t b[12]; bool slotBlank=true;
    for(uint8_t i=0;i<12;++i) { b[i]=storage.read(slot*12+i); if(b[i]!=255) { blank=false; slotBlank=false; } }
    if(slotBlank) continue;
    // Never roll back to an older valid counter after an uncertain/corrupt
    // record: that could reuse a boot ID already observed by Edge.
    if(b[0]!=0xa5||b[11]!=1) return false;
    uint32_t counter=0,inverse=0; uint16_t crc=0xffff;
    for(uint8_t i=0;i<4;++i) { counter|=uint32_t(b[1+i])<<(8*i); inverse|=uint32_t(b[5+i])<<(8*i); }
    for(uint8_t i=1;i<9;++i) crc=crcStep(crc,b[i]);
    crc=crcStep(crc,b[11]);
    if(inverse!=~counter||crc!=uint16_t(b[9]|uint16_t(b[10])<<8)||!counter) return false;
    if(counter>=highest) { if(counter==highest) return false; highest=counter; latest=slot; }
  }
  if((latest<0&&!blank)||highest==UINT32_MAX) return false;
  uint32_t counter=highest+1; uint8_t slot=uint8_t(latest+1)%8, b[12];
  b[0]=0xa5; b[11]=1; uint16_t crc=0xffff;
  for(uint8_t i=0;i<4;++i) { b[i+1]=uint8_t(counter>>(8*i)); b[i+5]=uint8_t((~counter)>>(8*i)); }
  for(uint8_t i=1;i<9;++i) crc=crcStep(crc,b[i]);
  crc=crcStep(crc,b[11]);
  b[9]=uint8_t(crc); b[10]=uint8_t(crc>>8);
  storage.update(slot*12,0); // Invalidate destination before writing a new record.
  for(uint8_t i=1;i<12;++i) storage.update(slot*12+i,b[i]);
  storage.update(slot*12,b[0]);
  for(uint8_t i=0;i<12;++i) if(storage.read(slot*12+i)!=b[i]) return false;
  for(uint8_t i=0;i<8;++i) {
    uint8_t a=(nameSpace>>(28-i*4))&15, b=(counter>>(28-i*4))&15;
    id[i]=char(a<10?'0'+a:'a'+a-10); id[8+i]=char(b<10?'0'+b:'a'+b-10);
  }
  id[16]=0; return true;
}
} // namespace hbnano
