#pragma once
#include <stdint.h>
#include <string>
#include <cassert>
#define OUTPUT 1
static unsigned gpioCalls=0;
inline void digitalWrite(int,int) { ++gpioCalls; }
inline void pinMode(int,int) { ++gpioCalls; }
inline int digitalRead(int) { ++gpioCalls; return 0; }
inline int analogRead(int) { ++gpioCalls; return 0; }
inline uint32_t millis() { return 0; }
struct FakeSerial {
  std::string input,output;
  size_t at=0;
  uint32_t baud=0;
  void begin(uint32_t value) { baud=value; }
  int available() const { return at<input.size(); }
  int read() { assert(at<input.size()); return uint8_t(input[at++]); }
  int availableForWrite() const { return 64; }
  void write(char c) { output+=c; }
};
static FakeSerial Serial;
