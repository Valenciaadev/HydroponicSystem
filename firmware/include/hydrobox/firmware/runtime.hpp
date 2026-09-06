#pragma once

#include <cstddef>
#include <cstdint>
#include <map>
#include <optional>
#include <string>
#include <vector>

#include "hydrobox/firmware/protocol.hpp"

namespace hydrobox::firmware {

enum class SampleStatus { kOk, kMissing, kError };

struct SensorSample {
  SampleStatus status{SampleStatus::kMissing};
  double value{};
  std::string error_code{"NOT_AVAILABLE"};
};

class HardwarePort {
 public:
  virtual ~HardwarePort() = default;
  virtual bool applyState(const std::string& actuator_key, bool state) = 0;
  virtual SensorSample readSensor(const std::string& sensor_key) = 0;
};

struct SensorCapability {
  std::string key;
  std::string unit;
  std::uint32_t min_period_ms{};
};

struct ActuatorCapability {
  std::string key;
  std::string operations;
  std::string feedback;
  std::uint32_t max_on_ms{};
};

struct RuntimeConfig {
  std::string boot_id;
  std::string device_id{"hydrobox_controller"};
  std::string firmware_version{"1.0.0-host"};
  std::uint32_t watchdog_ms{5000};
  std::size_t dedupe_capacity{64};
  std::uint32_t dedupe_window_ms{3600000};
  std::uint32_t telemetry_period_ms{1000};
  std::vector<SensorCapability> sensors;
  std::vector<ActuatorCapability> actuators;
};

class FirmwareRuntime final {
 public:
  FirmwareRuntime(RuntimeConfig config, HardwarePort& hardware);

  bool initialize();
  std::vector<Frame> handle(const Frame& frame, std::uint32_t now_ms);
  std::vector<Frame> protocolFailure(const std::string& code, std::uint32_t now_ms);
  void linkFailure(std::uint32_t now_ms);
  std::vector<Frame> tick(std::uint32_t now_ms);
  bool sessionActive() const noexcept;
  bool initialized() const noexcept;
  std::size_t commandRecordCount() const noexcept;

 private:
  struct CommandRecord {
    std::string signature;
    std::string actuator_key;
    std::uint32_t created_ms{};
    std::uint32_t due_ms{};
    bool active{};
    bool terminal{};
    std::vector<Frame> events;
  };

  RuntimeConfig config_;
  HardwarePort& hardware_;
  std::map<std::string, bool> states_;
  std::map<std::string, CommandRecord> commands_;
  std::map<std::string, std::pair<std::uint32_t, std::string>> on_deadlines_;
  std::optional<std::string> pending_session_;
  std::optional<std::string> active_session_;
  std::optional<std::uint32_t> last_heartbeat_ms_;
  std::uint32_t next_sequence_{1};
  std::uint32_t next_batch_sequence_{};
  std::uint32_t next_telemetry_ms_{};
  bool initialized_{};
  bool last_safe_apply_succeeded_{true};

  std::vector<Frame> handleHello(const Frame& frame, std::uint32_t now_ms);
  std::vector<Frame> handleSession(const Frame& frame, std::uint32_t now_ms);
  std::vector<Frame> handleHeartbeat(const Frame& frame, std::uint32_t now_ms);
  std::vector<Frame> handleCommand(const Frame& frame, std::uint32_t now_ms);
  std::vector<Frame> handleQuery(const Frame& frame, std::uint32_t now_ms);
  std::vector<Frame> telemetry(std::uint32_t now_ms);
  std::vector<Frame> applyAllSafe(std::uint32_t now_ms, const std::string& basis,
                                  const std::optional<std::string>& command_uuid);
  void validateConfig() const;
  void pruneRecords(std::uint32_t now_ms);
  bool reserveRecord(const std::string& uuid, CommandRecord record, std::uint32_t now_ms);
  bool sessionMatches(const Frame& frame) const;
  const ActuatorCapability* actuator(const std::string& key) const;
  Frame nextFrame(std::string type, std::map<std::string, std::string> fields);
  Frame ack(const std::string& uuid, const std::string& stage, std::uint32_t now_ms,
            const std::optional<std::string>& basis = std::nullopt);
  Frame state(const std::string& key, bool value, const std::string& basis,
              std::uint32_t now_ms,
              const std::optional<std::string>& command_uuid = std::nullopt);
  Frame error(const std::string& code, const std::string& scope, bool terminal,
              std::uint32_t now_ms,
              const std::optional<std::string>& command_uuid = std::nullopt,
              const std::optional<std::string>& stage = std::nullopt,
              const std::optional<std::uint32_t>& ref_seq = std::nullopt);
  std::vector<Frame> replay(const CommandRecord& record);
};

}  // namespace hydrobox::firmware
