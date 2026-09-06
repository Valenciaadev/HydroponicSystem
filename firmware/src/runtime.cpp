#include "hydrobox/firmware/runtime.hpp"

#include <algorithm>
#include <array>
#include <cctype>
#include <cmath>
#include <iomanip>
#include <limits>
#include <set>
#include <sstream>
#include <stdexcept>
#include <utility>

namespace hydrobox::firmware {
namespace {

const std::map<std::string, std::string> kRequiredSensors = {
    {"air_humidity", "percent"},       {"air_temperature", "degC"},
    {"orp", "mV"},                    {"ph", "pH"},
    {"water_level", "cm"},            {"water_temperature", "degC"},
};

const std::set<std::string> kRequiredActuators = {
    "fan", "flora_bloom_pump", "flora_grow_pump", "flora_micro_pump",
    "led_lamp", "water_pump",
};

bool reached(std::uint32_t now, std::uint32_t deadline) noexcept {
  return static_cast<std::int32_t>(now - deadline) >= 0;
}

std::uint32_t elapsed(std::uint32_t now, std::uint32_t then) noexcept {
  return now - then;
}

std::uint32_t parseUnsigned(const std::string& value) {
  return static_cast<std::uint32_t>(std::stoull(value));
}

std::string commandSignature(const Frame& frame) {
  std::string signature = frame.type;
  for (const auto& [name, value] : frame.fields) {
    signature += "|" + name + "=" + value;
  }
  return signature;
}

bool operationAllowed(const ActuatorCapability& capability, const std::string& operation) {
  std::size_t start = 0;
  while (true) {
    const auto end = capability.operations.find(',', start);
    if (capability.operations.substr(start, end - start) == operation) return true;
    if (end == std::string::npos) return false;
    start = end + 1;
  }
}

std::string formatValue(double value) {
  if (!std::isfinite(value)) throw std::invalid_argument("sensor value must be finite");
  std::ostringstream output;
  output << std::setprecision(std::numeric_limits<double>::max_digits10) << value;
  return output.str();
}

bool isErrorCode(const std::string& value) {
  if (value.empty() || value.size() > 48 || value.front() < 'A' || value.front() > 'Z') {
    return false;
  }
  return std::all_of(value.begin() + 1, value.end(), [](unsigned char character) {
    return (character >= 'A' && character <= 'Z') ||
           (character >= '0' && character <= '9') || character == '_';
  });
}

}  // namespace

FirmwareRuntime::FirmwareRuntime(RuntimeConfig config, HardwarePort& hardware)
    : config_(std::move(config)), hardware_(hardware) {
  validateConfig();
  for (const auto& capability : config_.actuators) states_.emplace(capability.key, false);
}

bool FirmwareRuntime::initialize() {
  initialized_ = true;
  for (auto& [key, current] : states_) {
    if (!hardware_.applyState(key, false)) initialized_ = false;
    current = false;
  }
  active_session_.reset();
  pending_session_.reset();
  last_heartbeat_ms_.reset();
  on_deadlines_.clear();
  return initialized_;
}

std::vector<Frame> FirmwareRuntime::handle(const Frame& frame, std::uint32_t now_ms) {
  ProtocolV1::validateInbound(frame);
  if (frame.type == "HELLO") return handleHello(frame, now_ms);
  if (frame.type == "SESSION") return handleSession(frame, now_ms);
  if (frame.type == "HEARTBEAT") return handleHeartbeat(frame, now_ms);
  if (frame.type == "COMMAND") return handleCommand(frame, now_ms);
  if (frame.type == "QUERY") return handleQuery(frame, now_ms);
  return {error("UNSUPPORTED_TYPE", "frame", false, now_ms, std::nullopt,
                std::nullopt, frame.seq)};
}

std::vector<Frame> FirmwareRuntime::protocolFailure(const std::string& code,
                                                    std::uint32_t now_ms) {
  return {error(isErrorCode(code) ? code : "INTERNAL_ERROR", "frame", false, now_ms)};
}

void FirmwareRuntime::linkFailure(std::uint32_t now_ms) {
  (void)applyAllSafe(now_ms, "safe_state_applied", std::nullopt);
  for (auto& [uuid, record] : commands_) {
    if (!record.active) continue;
    record.active = false;
    record.terminal = true;
    auto terminal = error("HARDWARE_FAULT", "command", true, now_ms, uuid, "execute");
    record.events.push_back(std::move(terminal));
  }
  on_deadlines_.clear();
  active_session_.reset();
  last_heartbeat_ms_.reset();
  if (!last_safe_apply_succeeded_) initialized_ = false;
}

std::vector<Frame> FirmwareRuntime::tick(std::uint32_t now_ms) {
  std::vector<Frame> events;
  if (active_session_ && last_heartbeat_ms_ &&
      elapsed(now_ms, *last_heartbeat_ms_) >= config_.watchdog_ms) {
    const auto safe_events = applyAllSafe(now_ms, "safe_state_applied", std::nullopt);
    events.insert(events.end(), safe_events.begin(), safe_events.end());
    for (auto& [uuid, record] : commands_) {
      if (!record.active) continue;
      record.active = false;
      record.terminal = true;
      auto terminal = error("WATCHDOG_TIMEOUT", "command", true, now_ms, uuid, "execute");
      record.events.push_back(terminal);
      events.push_back(std::move(terminal));
    }
    if (!last_safe_apply_succeeded_) {
      events.push_back(error("HARDWARE_FAULT", "link", false, now_ms,
                             std::nullopt, "execute"));
      initialized_ = false;
    }
    on_deadlines_.clear();
    events.push_back(error("WATCHDOG_TIMEOUT", "link", false, now_ms, std::nullopt, "link"));
    active_session_.reset();
    last_heartbeat_ms_.reset();
    pruneRecords(now_ms);
    return events;
  }

  for (auto& [uuid, record] : commands_) {
    if (!record.active || !reached(now_ms, record.due_ms)) continue;
    record.active = false;
    record.terminal = true;
    const bool safe = hardware_.applyState(record.actuator_key, false);
    if (safe) {
      states_[record.actuator_key] = false;
      auto report = state(record.actuator_key, false, "safe_state_applied", now_ms, uuid);
      record.events.push_back(report);
      events.push_back(std::move(report));
    }
    auto terminal = safe ? ack(uuid, "completed", now_ms, "safe_state_applied")
                         : error("HARDWARE_FAULT", "command", true, now_ms, uuid, "execute");
    record.events.push_back(terminal);
    events.push_back(std::move(terminal));
  }

  for (auto item = on_deadlines_.begin(); item != on_deadlines_.end();) {
    if (!reached(now_ms, item->second.first)) {
      ++item;
      continue;
    }
    const auto key = item->first;
    const auto uuid = item->second.second;
    const bool safe = hardware_.applyState(key, false);
    if (safe) {
      states_[key] = false;
      events.push_back(state(key, false, "safe_state_applied", now_ms, uuid));
    } else {
      events.push_back(error("HARDWARE_FAULT", "command", false, now_ms, uuid, "execute"));
      initialized_ = false;
    }
    item = on_deadlines_.erase(item);
  }

  if (active_session_ && reached(now_ms, next_telemetry_ms_)) {
    auto samples = telemetry(now_ms);
    events.insert(events.end(), samples.begin(), samples.end());
    next_telemetry_ms_ = now_ms + config_.telemetry_period_ms;
  }
  pruneRecords(now_ms);
  return events;
}

bool FirmwareRuntime::sessionActive() const noexcept { return active_session_.has_value(); }

bool FirmwareRuntime::initialized() const noexcept { return initialized_; }

std::size_t FirmwareRuntime::commandRecordCount() const noexcept { return commands_.size(); }

std::vector<Frame> FirmwareRuntime::handleHello(const Frame& frame, std::uint32_t now_ms) {
  (void)applyAllSafe(now_ms, "safe_state_applied", std::nullopt);
  for (auto& [uuid, record] : commands_) {
    if (!record.active) continue;
    record.active = false;
    record.terminal = true;
    auto terminal = error("PREEMPTED", "command", true, now_ms, uuid, "execute");
    record.events.push_back(std::move(terminal));
  }
  on_deadlines_.clear();
  pending_session_ = frame.fields.at("edge_session");
  active_session_.reset();
  last_heartbeat_ms_.reset();
  if (!initialized_ || !last_safe_apply_succeeded_) {
    initialized_ = false;
    return {error("HARDWARE_FAULT", "link", false, now_ms, std::nullopt, "link", frame.seq)};
  }
  std::vector<Frame> events;
  events.push_back(nextFrame("READY", {
      {"boot_id", config_.boot_id},
      {"capability_count", std::to_string(config_.sensors.size() + config_.actuators.size())},
      {"dedupe_capacity", std::to_string(config_.dedupe_capacity)},
      {"dedupe_window_ms", std::to_string(config_.dedupe_window_ms)},
      {"device_id", config_.device_id},
      {"firmware", config_.firmware_version},
      {"max_frame", std::to_string(kMaxFrameBytes)},
      {"version", "1"},
      {"watchdog_ms", std::to_string(config_.watchdog_ms)},
  }));
  for (const auto& sensor : config_.sensors) {
    events.push_back(nextFrame("CAPABILITY", {
        {"key", sensor.key}, {"kind", "sensor"},
        {"min_period_ms", std::to_string(sensor.min_period_ms)}, {"unit", sensor.unit},
    }));
  }
  for (const auto& output : config_.actuators) {
    events.push_back(nextFrame("CAPABILITY", {
        {"feedback", output.feedback}, {"key", output.key}, {"kind", "actuator"},
        {"max_on_ms", std::to_string(output.max_on_ms)}, {"operations", output.operations},
        {"safe_state", "0"},
    }));
  }
  events.push_back(nextFrame("CAPS_END", {
      {"count", std::to_string(config_.sensors.size() + config_.actuators.size())},
  }));
  return events;
}

std::vector<Frame> FirmwareRuntime::handleSession(const Frame& frame, std::uint32_t now_ms) {
  if (!initialized_) return {error("HARDWARE_FAULT", "link", false, now_ms, std::nullopt, "link")};
  if (frame.fields.at("boot_id") != config_.boot_id || !pending_session_ ||
      frame.fields.at("edge_session") != *pending_session_) {
    return {error("SESSION_MISMATCH", "link", false, now_ms, std::nullopt, "link", frame.seq)};
  }
  (void)applyAllSafe(now_ms, "safe_state_applied", std::nullopt);
  if (!last_safe_apply_succeeded_) {
    initialized_ = false;
    active_session_.reset();
    last_heartbeat_ms_.reset();
    return {error("HARDWARE_FAULT", "link", false, now_ms, std::nullopt, "link", frame.seq)};
  }
  active_session_ = *pending_session_;
  last_heartbeat_ms_ = now_ms;
  next_telemetry_ms_ = now_ms + config_.telemetry_period_ms;
  std::vector<Frame> events;
  events.push_back(nextFrame("HEARTBEAT", {
      {"boot_id", config_.boot_id}, {"edge_session", *active_session_},
      {"queue_depth", "0"}, {"role", "arduino"}, {"safety", "armed"},
      {"uptime_ms", std::to_string(now_ms)},
  }));
  for (const auto& [key, value] : states_) {
    events.push_back(state(key, value, "safe_state_applied", now_ms));
  }
  return events;
}

std::vector<Frame> FirmwareRuntime::handleHeartbeat(const Frame& frame, std::uint32_t now_ms) {
  if (!sessionMatches(frame)) {
    return {error(active_session_ ? "SESSION_MISMATCH" : "NOT_READY", "link", false,
                  now_ms, std::nullopt, "link", frame.seq)};
  }
  last_heartbeat_ms_ = now_ms;
  return {nextFrame("HEARTBEAT", {
      {"boot_id", config_.boot_id}, {"edge_session", *active_session_},
      {"queue_depth", "0"}, {"role", "arduino"}, {"safety", "armed"},
      {"uptime_ms", std::to_string(now_ms)},
  })};
}

std::vector<Frame> FirmwareRuntime::handleCommand(const Frame& frame, std::uint32_t now_ms) {
  const auto& uuid = frame.fields.at("command_uuid");
  if (!active_session_) return {error("NOT_READY", "command", true, now_ms, uuid, "accept", frame.seq)};
  if (!sessionMatches(frame)) return {error("SESSION_MISMATCH", "command", true, now_ms, uuid, "accept", frame.seq)};

  const auto signature = commandSignature(frame);
  const auto existing = commands_.find(uuid);
  if (existing != commands_.end()) {
    if (existing->second.signature != signature) {
      return {error("IDEMPOTENCY_CONFLICT", "command", true, now_ms, uuid, "accept", frame.seq)};
    }
    return replay(existing->second);
  }
  if (reached(now_ms, parseUnsigned(frame.fields.at("expires_uptime_ms")))) {
    return {error("COMMAND_EXPIRED", "command", true, now_ms, uuid, "accept", frame.seq)};
  }

  const auto& operation = frame.fields.at("operation");
  const ActuatorCapability* capability = nullptr;
  if (operation != "all_off") {
    capability = actuator(frame.fields.at("actuator_key"));
    if (capability == nullptr) {
      return {error("UNKNOWN_ACTUATOR", "command", true, now_ms, uuid, "accept", frame.seq)};
    }
    if (!operationAllowed(*capability, operation)) {
      return {error("UNSUPPORTED_OPERATION", "command", true, now_ms, uuid, "accept", frame.seq)};
    }
    if (operation == "run_for" && parseUnsigned(frame.fields.at("duration_ms")) > capability->max_on_ms) {
      return {error("SAFETY_LIMIT", "command", true, now_ms, uuid, "accept", frame.seq)};
    }
    const bool active_on_key = std::any_of(commands_.begin(), commands_.end(), [&](const auto& item) {
      return item.second.active && item.second.actuator_key == capability->key;
    });
    if (active_on_key || (operation == "run_for" && states_.at(capability->key))) {
      return {error("BUSY", "command", true, now_ms, uuid, "accept", frame.seq)};
    }
  }

  CommandRecord record{signature, operation == "all_off" ? "" : capability->key,
                       now_ms, 0, false, false, {}};
  if (!reserveRecord(uuid, std::move(record), now_ms)) {
    return {error("BUSY", "command", true, now_ms, uuid, "accept", frame.seq)};
  }
  auto& stored = commands_.at(uuid);
  auto accepted = ack(uuid, "accepted", now_ms);
  stored.events.push_back(accepted);
  std::vector<Frame> events{accepted};

  if (operation == "all_off") {
    for (auto& [other_uuid, other] : commands_) {
      if (other_uuid == uuid || !other.active) continue;
      other.active = false;
      other.terminal = true;
      auto terminal = error("PREEMPTED", "command", true, now_ms, other_uuid, "execute");
      other.events.push_back(terminal);
      events.push_back(std::move(terminal));
    }
    auto safe = applyAllSafe(now_ms, "safe_state_applied", uuid);
    on_deadlines_.clear();
    events.insert(events.end(), safe.begin(), safe.end());
    const bool all_safe = last_safe_apply_succeeded_ &&
        std::all_of(states_.begin(), states_.end(), [](const auto& item) { return !item.second; });
    auto terminal = all_safe ? ack(uuid, "completed", now_ms, "safe_state_applied")
                             : error("HARDWARE_FAULT", "command", true, now_ms, uuid, "execute");
    stored.terminal = true;
    stored.events.insert(stored.events.end(), safe.begin(), safe.end());
    stored.events.push_back(terminal);
    events.push_back(std::move(terminal));
    return events;
  }

  const bool requested_state = operation == "run_for" || frame.fields.at("state") == "1";
  if (!hardware_.applyState(capability->key, requested_state)) {
    stored.terminal = true;
    auto terminal = error("HARDWARE_FAULT", "command", true, now_ms, uuid, "execute");
    stored.events.push_back(terminal);
    events.push_back(std::move(terminal));
    return events;
  }
  states_[capability->key] = requested_state;
  auto report = state(capability->key, requested_state, "output_applied", now_ms, uuid);
  stored.events.push_back(report);
  events.push_back(std::move(report));
  if (operation == "run_for") {
    stored.active = true;
    stored.due_ms = now_ms + parseUnsigned(frame.fields.at("duration_ms"));
  } else {
    if (requested_state) {
      on_deadlines_[capability->key] = {now_ms + capability->max_on_ms, uuid};
    } else {
      on_deadlines_.erase(capability->key);
    }
    stored.terminal = true;
    auto terminal = ack(uuid, "completed", now_ms, "output_applied");
    stored.events.push_back(terminal);
    events.push_back(std::move(terminal));
  }
  return events;
}

std::vector<Frame> FirmwareRuntime::handleQuery(const Frame& frame, std::uint32_t now_ms) {
  if (!active_session_) return {error("NOT_READY", "command", false, now_ms, std::nullopt, "accept", frame.seq)};
  if (!sessionMatches(frame)) return {error("SESSION_MISMATCH", "command", false, now_ms, std::nullopt, "accept", frame.seq)};
  if (frame.fields.at("target") == "states") {
    std::vector<Frame> events;
    for (const auto& [key, value] : states_) events.push_back(state(key, value, "output_applied", now_ms));
    return events;
  }
  const auto item = commands_.find(frame.fields.at("command_uuid"));
  if (item == commands_.end()) {
    return {error("UNKNOWN_COMMAND", "command", true, now_ms,
                  frame.fields.at("command_uuid"), "accept", frame.seq)};
  }
  return replay(item->second);
}

std::vector<Frame> FirmwareRuntime::telemetry(std::uint32_t now_ms) {
  std::vector<Frame> events;
  const auto batch = next_batch_sequence_++;
  for (std::size_t index = 0; index < config_.sensors.size(); ++index) {
    const auto& sensor = config_.sensors[index];
    const auto sample = hardware_.readSensor(sensor.key);
    std::map<std::string, std::string> fields = {
        {"batch_seq", std::to_string(batch)}, {"batch_size", std::to_string(config_.sensors.size())},
        {"boot_id", config_.boot_id}, {"edge_session", *active_session_},
        {"index", std::to_string(index)}, {"sensor_key", sensor.key},
        {"unit", sensor.unit}, {"uptime_ms", std::to_string(now_ms)},
    };
    if (sample.status == SampleStatus::kOk) {
      try {
        fields["status"] = "ok";
        fields["value"] = formatValue(sample.value);
      } catch (const std::invalid_argument&) {
        fields["status"] = "error";
        fields["error_code"] = "INVALID_VALUE";
      }
    } else {
      fields["status"] = sample.status == SampleStatus::kMissing ? "missing" : "error";
      fields["error_code"] = isErrorCode(sample.error_code) ? sample.error_code : "INTERNAL_ERROR";
    }
    events.push_back(nextFrame("TELEMETRY", std::move(fields)));
  }
  return events;
}

std::vector<Frame> FirmwareRuntime::applyAllSafe(
    std::uint32_t now_ms, const std::string& basis,
    const std::optional<std::string>& command_uuid) {
  std::vector<Frame> events;
  last_safe_apply_succeeded_ = true;
  for (auto& [key, current] : states_) {
    const bool applied = hardware_.applyState(key, false);
    if (!applied) last_safe_apply_succeeded_ = false;
    if (applied && current) events.push_back(state(key, false, basis, now_ms, command_uuid));
    if (applied) {
      current = false;
      on_deadlines_.erase(key);
    }
  }
  return events;
}

void FirmwareRuntime::validateConfig() const {
  const bool valid_boot_id = config_.boot_id.size() == 16 &&
      std::all_of(config_.boot_id.begin(), config_.boot_id.end(), [](unsigned char character) {
        return std::isdigit(character) != 0 || (character >= 'a' && character <= 'f');
      });
  if (!valid_boot_id || config_.watchdog_ms < 1000 ||
      config_.watchdog_ms > 120000 || config_.dedupe_capacity == 0 ||
      config_.dedupe_capacity > 4096 || config_.dedupe_window_ms < 1000 ||
      config_.dedupe_window_ms > 86400000 || config_.telemetry_period_ms == 0) {
    throw std::invalid_argument("invalid firmware runtime limits");
  }
  std::map<std::string, std::string> sensors;
  for (const auto& item : config_.sensors) {
    if (item.min_period_ms < 100 || item.min_period_ms > 3600000 ||
        !sensors.emplace(item.key, item.unit).second ||
        config_.telemetry_period_ms < item.min_period_ms) {
      throw std::invalid_argument("invalid sensor capability");
    }
  }
  if (sensors != kRequiredSensors) throw std::invalid_argument("six canonical sensors are required");
  std::set<std::string> actuators;
  for (const auto& item : config_.actuators) {
    const bool valid_feedback = item.feedback == "none" || item.feedback == "output" ||
                                item.feedback == "physical";
    const auto operations = item.operations == "run_for" || item.operations == "set_state" ||
                            item.operations == "run_for,set_state" ||
                            item.operations == "set_state,run_for";
    if (item.max_on_ms == 0 || item.max_on_ms > 86400000 || !valid_feedback || !operations ||
        !actuators.insert(item.key).second) {
      throw std::invalid_argument("invalid actuator capability");
    }
  }
  if (actuators != kRequiredActuators) throw std::invalid_argument("six canonical actuators are required");
}

void FirmwareRuntime::pruneRecords(std::uint32_t now_ms) {
  for (auto item = commands_.begin(); item != commands_.end();) {
    if (item->second.terminal && elapsed(now_ms, item->second.created_ms) >= config_.dedupe_window_ms) {
      item = commands_.erase(item);
    } else {
      ++item;
    }
  }
}

bool FirmwareRuntime::reserveRecord(const std::string& uuid, CommandRecord record,
                                    std::uint32_t now_ms) {
  pruneRecords(now_ms);
  // Never evict a UUID before the advertised window: accepting it again could
  // repeat a physical action. Backpressure is safer than ambiguous replay.
  if (commands_.size() >= config_.dedupe_capacity) return false;
  commands_.emplace(uuid, std::move(record));
  return true;
}

bool FirmwareRuntime::sessionMatches(const Frame& frame) const {
  return active_session_ && frame.fields.at("edge_session") == *active_session_ &&
         frame.fields.at("boot_id") == config_.boot_id;
}

const ActuatorCapability* FirmwareRuntime::actuator(const std::string& key) const {
  const auto found = std::find_if(config_.actuators.begin(), config_.actuators.end(),
                                  [&](const auto& item) { return item.key == key; });
  return found == config_.actuators.end() ? nullptr : &*found;
}

Frame FirmwareRuntime::nextFrame(std::string type, std::map<std::string, std::string> fields) {
  const auto sequence = next_sequence_++;
  return {std::move(type), sequence, std::move(fields)};
}

Frame FirmwareRuntime::ack(const std::string& uuid, const std::string& stage,
                           std::uint32_t now_ms, const std::optional<std::string>& basis) {
  std::map<std::string, std::string> fields = {
      {"boot_id", config_.boot_id}, {"command_uuid", uuid},
      {"edge_session", *active_session_}, {"stage", stage},
      {"uptime_ms", std::to_string(now_ms)},
  };
  if (basis) fields["basis"] = *basis;
  return nextFrame("ACK", std::move(fields));
}

Frame FirmwareRuntime::state(const std::string& key, bool value, const std::string& basis,
                             std::uint32_t now_ms,
                             const std::optional<std::string>& command_uuid) {
  std::map<std::string, std::string> fields = {
      {"actuator_key", key}, {"basis", basis}, {"boot_id", config_.boot_id},
      {"state", value ? "1" : "0"}, {"uptime_ms", std::to_string(now_ms)},
  };
  if (active_session_) fields["edge_session"] = *active_session_;
  if (command_uuid) fields["command_uuid"] = *command_uuid;
  return nextFrame("STATE", std::move(fields));
}

Frame FirmwareRuntime::error(const std::string& code, const std::string& scope,
                             bool terminal, std::uint32_t now_ms,
                             const std::optional<std::string>& command_uuid,
                             const std::optional<std::string>& stage,
                             const std::optional<std::uint32_t>& ref_seq) {
  std::map<std::string, std::string> fields = {
      {"code", code}, {"scope", scope}, {"terminal", terminal ? "1" : "0"},
      {"uptime_ms", std::to_string(now_ms)},
  };
  if (active_session_) {
    fields["boot_id"] = config_.boot_id;
    fields["edge_session"] = *active_session_;
  }
  if (command_uuid) fields["command_uuid"] = *command_uuid;
  if (stage) fields["stage"] = *stage;
  if (ref_seq) fields["ref_seq"] = std::to_string(*ref_seq);
  return nextFrame("ERROR", std::move(fields));
}

std::vector<Frame> FirmwareRuntime::replay(const CommandRecord& record) {
  std::vector<Frame> events;
  events.reserve(record.events.size());
  for (const auto& cached : record.events) events.push_back(nextFrame(cached.type, cached.fields));
  return events;
}

}  // namespace hydrobox::firmware
