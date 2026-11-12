// Test the ACTUAL .ino and delivered unconfigured header, with Arduino API fakes.
#include <iostream>
#include "../arduino/HydroBoxNano/HydroBoxNano.ino"
int main() {
  setup();
  assert(gpioCalls==0);
  assert(EEPROM.reads==0&&EEPROM.writes==0);
  assert(Serial.baud==115200);
  Serial.input="HBX|1|HELLO|seq=1|edge_session=11111111-1111-4111-8111-111111111111|heartbeat_ms=1000|max_frame=512|versions=1|crc=EC29\n";
  for(unsigned i=0;i<10000;++i) loop();
  assert(gpioCalls==0);
  assert(EEPROM.reads==0&&EEPROM.writes==0);
  assert(Serial.output.find("HARDWARE_FAULT")!=std::string::npos);
  assert(Serial.output.find("READY")==std::string::npos);
  assert(Serial.output.find("ACK")==std::string::npos);
  std::cout<<"DISABLED_SKETCH_OK: zero GPIO/ADC/EEPROM operations and no false READY/ACK\n";
}
