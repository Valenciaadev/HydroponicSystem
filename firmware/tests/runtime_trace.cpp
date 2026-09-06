#include "hydrobox/firmware/runtime.hpp"

#include <iostream>
#include <map>
#include <string>
#include <vector>

using namespace hydrobox::firmware;

namespace {

struct TraceHardware final : HardwarePort {
  std::map<std::string, bool> states;
  bool applyState(const std::string& key, bool state) override {
    states[key] = state;
    return true;
  }
  SensorSample readSensor(const std::string& key) override {
    if (key == "water_level") return {SampleStatus::kOk, 0.0, {}};
    if (key == "water_temperature") return {SampleStatus::kMissing, 0.0, "TIMEOUT"};
    return {SampleStatus::kOk, 20.5, {}};
  }
};

RuntimeConfig config() {
  return {
      "0123456789abcdef", "hydrobox_controller", "1.0.0-host", 5000, 64, 3600000, 1000,
      {{"air_humidity", "percent", 1000}, {"air_temperature", "degC", 1000},
       {"orp", "mV", 1000}, {"ph", "pH", 1000}, {"water_level", "cm", 1000},
       {"water_temperature", "degC", 1000}},
      {{"fan", "run_for,set_state", "output", 60000},
       {"flora_bloom_pump", "run_for,set_state", "output", 60000},
       {"flora_grow_pump", "run_for,set_state", "output", 60000},
       {"flora_micro_pump", "run_for,set_state", "output", 60000},
       {"led_lamp", "run_for,set_state", "output", 60000},
       {"water_pump", "run_for,set_state", "output", 60000}},
  };
}

void emit(const std::vector<Frame>& frames) {
  for (const auto& frame : frames) std::cout << ProtocolV1::encode(frame);
}

}  // namespace

int main() {
  constexpr char session[] = "11111111-1111-4111-8111-111111111111";
  constexpr char boot[] = "0123456789abcdef";
  TraceHardware hardware;
  FirmwareRuntime runtime(config(), hardware);
  if (!runtime.initialize()) return 1;

  emit(runtime.handle({"HELLO", 1, {{"edge_session", session}, {"heartbeat_ms", "1000"},
                                    {"max_frame", "512"}, {"versions", "1"}}}, 0));
  emit(runtime.handle({"SESSION", 2, {{"action", "activate"}, {"boot_id", boot},
                                      {"edge_session", session}}}, 0));
  emit(runtime.handle({"HEARTBEAT", 3, {{"boot_id", boot}, {"edge_session", session},
                                        {"role", "edge"}, {"safety", "armed"},
                                        {"uptime_ms", "0"}}}, 0));
  emit(runtime.handle({"COMMAND", 4, {{"actuator_key", "flora_micro_pump"},
      {"boot_id", boot}, {"command_uuid", "22222222-2222-4222-8222-222222222222"},
      {"duration_ms", "100"}, {"edge_session", session}, {"expires_uptime_ms", "30000"},
      {"operation", "run_for"}}}, 1));
  emit(runtime.tick(101));
  emit(runtime.tick(1000));
  emit(runtime.handle({"COMMAND", 5, {{"actuator_key", "fan"}, {"boot_id", boot},
      {"command_uuid", "33333333-3333-4333-8333-333333333333"},
      {"duration_ms", "10"}, {"edge_session", session}, {"expires_uptime_ms", "999"},
      {"operation", "run_for"}}}, 1000));
  emit(runtime.handle({"QUERY", 6, {{"boot_id", boot}, {"edge_session", session},
                                    {"target", "states"}}}, 1000));
  return 0;
}
