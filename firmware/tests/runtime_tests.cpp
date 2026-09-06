#include "hydrobox/firmware/runtime.hpp"

#include <cstdlib>
#include <iomanip>
#include <iostream>
#include <map>
#include <set>
#include <sstream>
#include <string>
#include <utility>
#include <vector>

using hydrobox::firmware::ActuatorCapability;
using hydrobox::firmware::FirmwareRuntime;
using hydrobox::firmware::Frame;
using hydrobox::firmware::HardwarePort;
using hydrobox::firmware::RuntimeConfig;
using hydrobox::firmware::SampleStatus;
using hydrobox::firmware::SensorCapability;
using hydrobox::firmware::SensorSample;

namespace {

constexpr char kBootId[] = "0123456789abcdef";
constexpr char kSession[] = "11111111-1111-4111-8111-111111111111";
constexpr char kUuid1[] = "22222222-2222-4222-8222-222222222222";
constexpr char kUuid2[] = "33333333-3333-4333-8333-333333333333";
constexpr char kUuid3[] = "44444444-4444-4444-8444-444444444444";

int failures = 0;

void expect(bool condition, const std::string& message) {
  if (!condition) {
    ++failures;
    std::cerr << "FAIL: " << message << '\n';
  }
}

struct FakeHardware final : HardwarePort {
  std::map<std::string, bool> states;
  std::map<std::string, SensorSample> samples;
  std::set<std::string> failing_outputs;
  std::size_t apply_calls{};

  bool applyState(const std::string& key, bool state) override {
    ++apply_calls;
    if (failing_outputs.count(key)) return false;
    states[key] = state;
    return true;
  }

  SensorSample readSensor(const std::string& key) override {
    const auto found = samples.find(key);
    return found == samples.end() ? SensorSample{} : found->second;
  }
};

RuntimeConfig config(std::size_t dedupe_capacity = 64, std::uint32_t dedupe_window = 3600000) {
  return {
      kBootId,
      "hydrobox_controller",
      "1.0.0-host",
      5000,
      dedupe_capacity,
      dedupe_window,
      1000,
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

Frame hello(std::uint32_t seq = 1) {
  return {"HELLO", seq, {{"edge_session", kSession}, {"heartbeat_ms", "1000"},
                         {"max_frame", "512"}, {"versions", "1"}}};
}

Frame session(std::uint32_t seq = 2, std::string boot_id = kBootId) {
  return {"SESSION", seq, {{"action", "activate"}, {"boot_id", std::move(boot_id)},
                           {"edge_session", kSession}}};
}

Frame heartbeat(std::uint32_t seq = 3) {
  return {"HEARTBEAT", seq, {{"boot_id", kBootId}, {"edge_session", kSession},
                             {"role", "edge"}, {"safety", "armed"}, {"uptime_ms", "0"}}};
}

Frame runFor(const std::string& uuid = kUuid1, std::uint32_t duration = 100,
             std::uint32_t expires = 30000, const std::string& key = "flora_micro_pump") {
  return {"COMMAND", 4, {{"actuator_key", key}, {"boot_id", kBootId},
                         {"command_uuid", uuid}, {"duration_ms", std::to_string(duration)},
                         {"edge_session", kSession}, {"expires_uptime_ms", std::to_string(expires)},
                         {"operation", "run_for"}}};
}

Frame setState(const std::string& uuid, bool state, std::uint32_t expires = 30000) {
  return {"COMMAND", 5, {{"actuator_key", "led_lamp"}, {"boot_id", kBootId},
                         {"command_uuid", uuid}, {"edge_session", kSession},
                         {"expires_uptime_ms", std::to_string(expires)},
                         {"operation", "set_state"}, {"state", state ? "1" : "0"}}};
}

Frame allOff() {
  return {"COMMAND", 6, {{"boot_id", kBootId}, {"command_uuid", kUuid3},
                         {"edge_session", kSession}, {"expires_uptime_ms", "30000"},
                         {"operation", "all_off"}}};
}

void activate(FirmwareRuntime& runtime, std::uint32_t now = 0) {
  expect(runtime.initialize(), "safe initialization succeeds");
  (void)runtime.handle(hello(), now);
  (void)runtime.handle(session(), now);
  expect(runtime.sessionActive(), "session activates");
}

std::size_t countType(const std::vector<Frame>& events, const std::string& type) {
  std::size_t count = 0;
  for (const auto& event : events) {
    if (event.type == type) ++count;
  }
  return count;
}

bool hasCode(const std::vector<Frame>& events, const std::string& code) {
  for (const auto& event : events) {
    const auto found = event.fields.find("code");
    if (event.type == "ERROR" && found != event.fields.end() && found->second == code) return true;
  }
  return false;
}

bool hasStage(const std::vector<Frame>& events, const std::string& stage) {
  for (const auto& event : events) {
    const auto found = event.fields.find("stage");
    if (event.type == "ACK" && found != event.fields.end() && found->second == stage) return true;
  }
  return false;
}

std::string uuidFor(std::uint32_t value) {
  std::ostringstream output;
  output << "00000000-0000-4000-8000-" << std::hex << std::setw(12)
         << std::setfill('0') << value;
  return output.str();
}

void testSafeBootAndHandshake() {
  FakeHardware hardware;
  FirmwareRuntime runtime(config(), hardware);
  expect(runtime.initialize(), "safe boot succeeds");
  expect(hardware.apply_calls == 6, "safe boot writes every output before link use");
  const auto capabilities = runtime.handle(hello(), 10);
  expect(capabilities.size() == 14, "HELLO emits READY, twelve capabilities and CAPS_END");
  expect(capabilities.front().type == "READY", "READY is first handshake response");
  expect(capabilities.back().fields.at("count") == "12", "CAPS_END count is exact");
  const auto activated = runtime.handle(session(), 20);
  expect(activated.size() == 7 && activated.front().type == "HEARTBEAT",
         "SESSION emits armed heartbeat and six-state snapshot");
  expect(countType(activated, "STATE") == 6, "session snapshot covers every actuator");

  FakeHardware failed;
  failed.failing_outputs.insert("fan");
  FirmwareRuntime unavailable(config(), failed);
  expect(!unavailable.initialize(), "safe boot failure keeps runtime unavailable");
  expect(hasCode(unavailable.handle(hello(), 0), "HARDWARE_FAULT"),
         "unavailable runtime reports hardware fault instead of READY");
}

void testSessionAndCommandValidation() {
  FakeHardware hardware;
  FirmwareRuntime runtime(config(), hardware);
  expect(runtime.initialize(), "runtime initializes for session validation");
  expect(hasCode(runtime.handle(runFor(), 0), "NOT_READY"), "command before session is rejected");
  (void)runtime.handle(hello(), 0);
  expect(hasCode(runtime.handle(session(2, "fedcba9876543210"), 0), "SESSION_MISMATCH"),
         "wrong boot id cannot activate session");
  (void)runtime.handle(session(), 0);
  auto expired = runtime.handle(runFor(kUuid1, 100, 9), 10);
  expect(hasCode(expired, "COMMAND_EXPIRED") && !hardware.states["flora_micro_pump"],
         "expired command has no output effect");
  expect(hasCode(runtime.handle(runFor(kUuid2, 60001), 10), "SAFETY_LIMIT"),
         "max-on is enforced locally");
  expect(hasCode(runtime.handle(runFor(kUuid2, 10, 30000, "legacy_b1"), 10), "UNKNOWN_ACTUATOR"),
         "legacy aliases are not accepted");
}

void testRunForDedupeAndCompletion() {
  FakeHardware hardware;
  FirmwareRuntime runtime(config(), hardware);
  activate(runtime);
  const auto before = hardware.apply_calls;
  const auto accepted = runtime.handle(runFor(), 1000);
  expect(accepted.size() == 2 && accepted[0].fields.at("stage") == "accepted",
         "run_for separates accepted from later completed");
  expect(hardware.states["flora_micro_pump"], "run_for applies ON");
  const auto retry = runtime.handle(runFor(), 1001);
  expect(retry.size() == accepted.size() && hardware.apply_calls == before + 1,
         "same UUID and payload replays without re-execution");
  expect(hasCode(runtime.handle(runFor(kUuid1, 101), 1001), "IDEMPOTENCY_CONFLICT"),
         "same UUID with another payload is terminal conflict");
  const auto completed = runtime.tick(1100);
  expect(hasStage(completed, "completed") && countType(completed, "STATE") >= 1,
         "run_for completes only after local OFF");
  expect(!hardware.states["flora_micro_pump"], "run_for returns output to safe state");
  const auto final_retry = runtime.handle(runFor(), 2000);
  expect(final_retry.size() == 4 && final_retry.back().fields.at("stage") == "completed",
         "completed result remains replayable");
}

void testAllOffAndHardwareFailure() {
  FakeHardware hardware;
  FirmwareRuntime runtime(config(), hardware);
  activate(runtime);
  (void)runtime.handle(runFor(kUuid1, 10000), 10);
  const auto stopped = runtime.handle(allOff(), 20);
  expect(hasCode(stopped, "PREEMPTED"), "all_off terminates active command as preempted");
  expect(stopped.back().fields.at("stage") == "completed", "all_off completes after safe state");
  expect(!hardware.states["flora_micro_pump"], "all_off applies safe state");

  FakeHardware faulty;
  FirmwareRuntime failing(config(), faulty);
  activate(failing);
  faulty.failing_outputs.insert("flora_micro_pump");
  const auto result = failing.handle(runFor(), 10);
  expect(hasCode(result, "HARDWARE_FAULT") && !hasStage(result, "completed"),
         "failed ON never produces false completion");
}

void testSafeStateFailureAndReconnect() {
  FakeHardware hardware;
  FirmwareRuntime runtime(config(), hardware);
  activate(runtime);
  (void)runtime.handle(runFor(kUuid1, 100), 10);
  expect(hasCode(runtime.handle(runFor(kUuid2, 100), 11), "BUSY"),
         "one actuator cannot receive overlapping timed work");
  hardware.failing_outputs.insert("flora_micro_pump");
  const auto failed_off = runtime.tick(110);
  expect(hasCode(failed_off, "HARDWARE_FAULT") && hardware.states["flora_micro_pump"],
         "failed OFF remains reported internally as ON");
  bool false_safe_report = false;
  for (const auto& event : failed_off) {
    if (event.type == "STATE" && event.fields.at("actuator_key") == "flora_micro_pump" &&
        event.fields.at("state") == "0") {
      false_safe_report = true;
    }
  }
  expect(!false_safe_report, "failed OFF never emits a false safe STATE");

  FakeHardware reconnect_hardware;
  FirmwareRuntime reconnecting(config(), reconnect_hardware);
  activate(reconnecting);
  (void)reconnecting.handle(runFor(kUuid1, 10000), 1);
  (void)reconnecting.handle(hello(20), 2);
  expect(!reconnecting.sessionActive() && !reconnect_hardware.states["flora_micro_pump"],
         "new HELLO makes active outputs safe before replacing session");
  (void)reconnecting.handle(session(21), 3);
  const Frame prior_query{"QUERY", 22, {{"boot_id", kBootId}, {"command_uuid", kUuid1},
                                        {"edge_session", kSession}, {"target", "command"}}};
  expect(hasCode(reconnecting.handle(prior_query, 4), "PREEMPTED"),
         "reconnect preserves terminal evidence without replaying work");
}

void testSetStateMaxOnSafety() {
  FakeHardware hardware;
  FirmwareRuntime runtime(config(), hardware);
  activate(runtime);
  const auto result = runtime.handle(setState(kUuid1, true), 1);
  expect(hasStage(result, "completed") && hardware.states["led_lamp"],
         "set_state reports applied output");
  (void)runtime.handle(heartbeat(), 59000);
  const auto limited = runtime.tick(60001);
  expect(!hardware.states["led_lamp"], "set_state ON is bounded by local max-on");
  bool safe_report = false;
  for (const auto& event : limited) {
    if (event.type == "STATE" && event.fields.at("actuator_key") == "led_lamp" &&
        event.fields.at("state") == "0" && event.fields.at("basis") == "safe_state_applied") {
      safe_report = true;
    }
  }
  expect(safe_report, "max-on cutoff emits safe-state evidence");
}

void testWatchdogAndQuery() {
  FakeHardware hardware;
  FirmwareRuntime runtime(config(), hardware);
  activate(runtime);
  (void)runtime.handle(runFor(kUuid1, 10000), 1);
  (void)runtime.handle(heartbeat(), 100);
  const auto timeout = runtime.tick(5100);
  expect(hasCode(timeout, "WATCHDOG_TIMEOUT"), "watchdog failure is observable");
  expect(!runtime.sessionActive() && !hardware.states["flora_micro_pump"],
         "watchdog makes outputs safe and invalidates session");

  activate(runtime, 6000);
  const Frame states_query{"QUERY", 7, {{"boot_id", kBootId}, {"edge_session", kSession},
                                        {"target", "states"}}};
  expect(countType(runtime.handle(states_query, 6001), "STATE") == 6,
         "state query emits a complete snapshot");
  const Frame unknown_query{"QUERY", 8, {{"boot_id", kBootId},
      {"command_uuid", kUuid2}, {"edge_session", kSession}, {"target", "command"}}};
  expect(hasCode(runtime.handle(unknown_query, 6001), "UNKNOWN_COMMAND"),
         "unknown command query is explicit");
}

void testTelemetryDistinguishesZeroMissingAndError() {
  FakeHardware hardware;
  hardware.samples["water_level"] = {SampleStatus::kOk, 0.0, {}};
  hardware.samples["water_temperature"] = {SampleStatus::kMissing, 0.0, "TIMEOUT"};
  hardware.samples["ph"] = {SampleStatus::kError, 0.0, "SENSOR_FAULT"};
  FirmwareRuntime runtime(config(), hardware);
  activate(runtime);
  const auto events = runtime.tick(1000);
  expect(events.size() == 6 && countType(events, "TELEMETRY") == 6,
         "telemetry emits one six-sensor batch");
  std::map<std::string, Frame> by_sensor;
  for (const auto& event : events) by_sensor.emplace(event.fields.at("sensor_key"), event);
  expect(by_sensor.at("water_level").fields.at("value") == "0" &&
             by_sensor.at("water_level").fields.at("status") == "ok",
         "zero remains a valid measurement");
  expect(!by_sensor.at("water_temperature").fields.count("value") &&
             by_sensor.at("water_temperature").fields.at("error_code") == "TIMEOUT",
         "missing measurement has no fake value");
  expect(by_sensor.at("ph").fields.at("status") == "error", "sensor error is distinct");
}

void testDedupeCapacityUsesBackpressure() {
  FakeHardware hardware;
  FirmwareRuntime runtime(config(2, 1000), hardware);
  activate(runtime);
  (void)runtime.handle(setState(kUuid1, false), 1);
  (void)runtime.handle(setState(kUuid2, false), 2);
  expect(hasCode(runtime.handle(setState(kUuid3, false), 3), "BUSY"),
         "full dedupe window rejects work instead of evicting replay protection");
  expect(runtime.commandRecordCount() == 2, "dedupe cache remains bounded");
  expect(!hasCode(runtime.handle(setState(kUuid3, false, 30000), 1001), "BUSY"),
         "expired terminal record releases capacity");
  expect(runtime.commandRecordCount() == 2, "capacity remains bounded after pruning");
}

void testUint32WrapAndBoundedSoak() {
  FakeHardware hardware;
  FirmwareRuntime wrapping(config(), hardware);
  activate(wrapping, 0xFFFFFFF0U);
  const auto accepted = wrapping.handle(runFor(kUuid1, 32, 16), 0xFFFFFFF0U);
  expect(hasStage(accepted, "accepted"), "deadline after uint32 wrap is accepted");
  const auto completed = wrapping.tick(16);
  expect(hasStage(completed, "completed"), "run_for deadline completes across uint32 wrap");

  FakeHardware after_hardware;
  FirmwareRuntime after(config(), after_hardware);
  activate(after, 32);
  expect(hasCode(after.handle(runFor(kUuid1, 10, 16), 32), "COMMAND_EXPIRED"),
         "deadline before current uptime is rejected after wrap");

  FakeHardware soak_hardware;
  FirmwareRuntime soak(config(8, 1000), soak_hardware);
  activate(soak);
  for (std::uint32_t cycle = 1; cycle <= 256; ++cycle) {
    const auto now = cycle * 1001;
    (void)soak.handle(heartbeat(cycle + 10), now);
    (void)soak.handle(setState(uuidFor(cycle), false, now + 500), now);
    if (soak.commandRecordCount() > 8) {
      expect(false, "soak exceeded configured dedupe capacity");
      break;
    }
  }
  expect(soak.commandRecordCount() <= 2,
         "256-command soak prunes terminal records after the advertised window");
}

}  // namespace

int main() {
  testSafeBootAndHandshake();
  testSessionAndCommandValidation();
  testRunForDedupeAndCompletion();
  testAllOffAndHardwareFailure();
  testSafeStateFailureAndReconnect();
  testSetStateMaxOnSafety();
  testWatchdogAndQuery();
  testTelemetryDistinguishesZeroMissingAndError();
  testDedupeCapacityUsesBackpressure();
  testUint32WrapAndBoundedSoak();
  if (failures != 0) {
    std::cerr << failures << " firmware runtime assertion(s) failed\n";
    return EXIT_FAILURE;
  }
  std::cout << "firmware runtime tests passed\n";
  return EXIT_SUCCESS;
}
