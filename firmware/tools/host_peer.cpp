#include "hydrobox/firmware/application.hpp"

#include <chrono>
#include <cstdint>
#include <iostream>
#include <map>
#include <string>

using hydrobox::firmware::ActuatorCapability;
using hydrobox::firmware::ClockPort;
using hydrobox::firmware::FirmwareApplication;
using hydrobox::firmware::FirmwareRuntime;
using hydrobox::firmware::HardwarePort;
using hydrobox::firmware::RuntimeConfig;
using hydrobox::firmware::SampleStatus;
using hydrobox::firmware::SensorCapability;
using hydrobox::firmware::SensorSample;
using hydrobox::firmware::WirePort;

namespace {

class HostClock final : public ClockPort {
 public:
  HostClock() : started_(std::chrono::steady_clock::now()) {}

  std::uint32_t uptimeMs() const override {
    const auto elapsed = std::chrono::duration_cast<std::chrono::milliseconds>(
        std::chrono::steady_clock::now() - started_);
    return static_cast<std::uint32_t>(elapsed.count());
  }

 private:
  std::chrono::steady_clock::time_point started_;
};

class StdoutWire final : public WirePort {
 public:
  bool write(const std::string& wire) override {
    std::cout << wire << std::flush;
    return std::cout.good();
  }
};

class HostHardware final : public HardwarePort {
 public:
  bool applyState(const std::string& actuator_key, bool state) override {
    states_[actuator_key] = state;
    return true;
  }

  SensorSample readSensor(const std::string& sensor_key) override {
    const auto sample = samples_.find(sensor_key);
    if (sample == samples_.end()) {
      return {SampleStatus::kMissing, 0.0, "NOT_AVAILABLE"};
    }
    return {SampleStatus::kOk, sample->second, {}};
  }

 private:
  std::map<std::string, bool> states_;
  const std::map<std::string, double> samples_{{"air_humidity", 58.0},
                                               {"air_temperature", 24.5},
                                               {"orp", 310.0},
                                               {"ph", 6.2},
                                               {"water_level", 19.0},
                                               {"water_temperature", 22.5}};
};

RuntimeConfig hostConfig() {
  return {
      "0123456789abcdef", "hydrobox_host_peer", "1.0.0-host", 5000, 64,
      3600000, 1000,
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

}  // namespace

int main() {
  HostClock clock;
  StdoutWire wire;
  HostHardware hardware;
  FirmwareRuntime runtime(hostConfig(), hardware);
  FirmwareApplication application(runtime, clock, wire);
  if (!application.setup()) {
    std::cerr << "firmware host peer failed safe initialization\n";
    return 2;
  }

  std::string line;
  while (std::getline(std::cin, line)) {
    application.receive(line + "\n");
    application.poll();
    if (!application.transportHealthy()) {
      std::cerr << "firmware host peer lost its output transport\n";
      return 3;
    }
  }
  runtime.linkFailure(clock.uptimeMs());
  return 0;
}
