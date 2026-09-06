#include "hydrobox/firmware/application.hpp"

#include <cstdlib>
#include <iostream>
#include <map>
#include <string>
#include <vector>

#include "protocol_fixtures.generated.hpp"

using hydrobox::firmware::ActuatorCapability;
using hydrobox::firmware::ClockPort;
using hydrobox::firmware::FirmwareApplication;
using hydrobox::firmware::FirmwareRuntime;
using hydrobox::firmware::Frame;
using hydrobox::firmware::HardwarePort;
using hydrobox::firmware::ProtocolV1;
using hydrobox::firmware::RuntimeConfig;
using hydrobox::firmware::SensorCapability;
using hydrobox::firmware::SensorSample;
using hydrobox::firmware::WirePort;

namespace {

constexpr char kBootId[] = "0123456789abcdef";
constexpr char kSession[] = "11111111-1111-4111-8111-111111111111";
constexpr char kUuid[] = "22222222-2222-4222-8222-222222222222";
int failures = 0;

void expect(bool condition, const std::string& message) {
  if (!condition) {
    ++failures;
    std::cerr << "FAIL: " << message << '\n';
  }
}

struct FakeClock final : ClockPort {
  std::uint32_t now{};
  std::uint32_t uptimeMs() const override { return now; }
};

struct FakeWire final : WirePort {
  std::vector<std::string> writes;
  bool accepting{true};
  bool write(const std::string& wire) override {
    if (!accepting) return false;
    writes.push_back(wire);
    return true;
  }
};

struct FakeHardware final : HardwarePort {
  std::map<std::string, bool> states;
  std::size_t applies{};
  bool applyState(const std::string& key, bool state) override {
    ++applies;
    states[key] = state;
    return true;
  }
  SensorSample readSensor(const std::string&) override { return {}; }
};

RuntimeConfig config() {
  return {
      kBootId, "hydrobox_controller", "1.0.0-host", 5000, 64, 3600000, 1000,
      {
          SensorCapability{"air_humidity", "percent", 1000},
          SensorCapability{"air_temperature", "degC", 1000},
          SensorCapability{"orp", "mV", 1000},
          SensorCapability{"ph", "pH", 1000},
          SensorCapability{"water_level", "cm", 1000},
          SensorCapability{"water_temperature", "degC", 1000},
      },
      {
          ActuatorCapability{"fan", "run_for,set_state", "output", 60000},
          ActuatorCapability{"flora_bloom_pump", "run_for,set_state", "output", 60000},
          ActuatorCapability{"flora_grow_pump", "run_for,set_state", "output", 60000},
          ActuatorCapability{"flora_micro_pump", "run_for,set_state", "output", 60000},
          ActuatorCapability{"led_lamp", "run_for,set_state", "output", 60000},
          ActuatorCapability{"water_pump", "run_for,set_state", "output", 60000},
      },
  };
}

Frame session() {
  return {"SESSION", 2, {{"action", "activate"}, {"boot_id", kBootId},
                         {"edge_session", kSession}}};
}

Frame runFor() {
  return {"COMMAND", 3, {{"actuator_key", "flora_micro_pump"}, {"boot_id", kBootId},
                         {"command_uuid", kUuid}, {"duration_ms", "100"},
                         {"edge_session", kSession}, {"expires_uptime_ms", "30000"},
                         {"operation", "run_for"}}};
}

bool contains(const std::vector<std::string>& wires, const std::string& type,
              const std::string& field = {}, const std::string& value = {}) {
  for (const auto& wire : wires) {
    const auto frame = ProtocolV1::decode(wire);
    if (frame.type != type) continue;
    if (field.empty()) return true;
    const auto found = frame.fields.find(field);
    if (found != frame.fields.end() && found->second == value) return true;
  }
  return false;
}

void testSingleIncrementalLoop() {
  FakeHardware hardware;
  FakeClock clock;
  FakeWire wire;
  FirmwareRuntime runtime(config(), hardware);
  FirmwareApplication app(runtime, clock, wire);
  expect(app.setup() && hardware.applies == 6, "setup establishes safe boot through HAL");

  const std::string hello_wire = kValidFixtures[0].wire;
  app.receive(hello_wire.substr(0, 12));
  expect(wire.writes.empty(), "partial frame does not write a response");
  app.receive(hello_wire.substr(12));
  expect(wire.writes.size() == 14 && contains(wire.writes, "READY"),
         "one parser path publishes the complete handshake");

  wire.writes.clear();
  app.receive(ProtocolV1::encode(session()));
  expect(wire.writes.size() == 7 && contains(wire.writes, "HEARTBEAT", "safety", "armed"),
         "session activation publishes heartbeat and state snapshot");

  wire.writes.clear();
  app.receive(ProtocolV1::encode(runFor()));
  expect(contains(wire.writes, "ACK", "stage", "accepted") &&
             contains(wire.writes, "STATE", "state", "1"),
         "command travels through the same serialized application loop");
  clock.now = 100;
  wire.writes.clear();
  app.poll();
  expect(contains(wire.writes, "ACK", "stage", "completed") &&
             !hardware.states["flora_micro_pump"],
         "poll completes timed work without a blocking delay");
}

void testParserErrorHasNoHardwareEffect() {
  FakeHardware hardware;
  FakeClock clock;
  FakeWire wire;
  FirmwareRuntime runtime(config(), hardware);
  FirmwareApplication app(runtime, clock, wire);
  (void)app.setup();
  const auto before = hardware.applies;
  app.receive(kInvalidFixtures[0].wire);
  expect(hardware.applies == before, "BAD_CRC never reaches hardware");
  expect(wire.writes.size() == 1 && contains(wire.writes, "ERROR", "code", "BAD_CRC"),
         "parser failure is an observable protocol ERROR");
}

void testWriteFailureIsBoundedAndObservable() {
  FakeHardware hardware;
  FakeClock clock;
  FakeWire wire;
  FirmwareRuntime runtime(config(), hardware);
  FirmwareApplication app(runtime, clock, wire);
  (void)app.setup();
  app.receive(kValidFixtures[0].wire);
  app.receive(ProtocolV1::encode(session()));
  wire.writes.clear();
  wire.accepting = false;
  app.receive(ProtocolV1::encode(runFor()));
  expect(!app.transportHealthy() && wire.writes.empty(),
         "write failure is recorded without an unbounded retry queue");
  expect(!runtime.sessionActive() && !hardware.states["flora_micro_pump"],
         "write failure immediately returns an applied command to safe state");
}

}  // namespace

int main() {
  testSingleIncrementalLoop();
  testParserErrorHasNoHardwareEffect();
  testWriteFailureIsBoundedAndObservable();
  if (failures != 0) {
    std::cerr << failures << " firmware application assertion(s) failed\n";
    return EXIT_FAILURE;
  }
  std::cout << "firmware application tests passed\n";
  return EXIT_SUCCESS;
}
