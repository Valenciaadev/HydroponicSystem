#pragma once
#include <stdint.h>
struct DisabledEEPROM {
  unsigned writes=0,reads=0;
  uint8_t read(unsigned) { ++reads; return 255; }
  void update(unsigned,uint8_t) { ++writes; }
};
static DisabledEEPROM EEPROM;
