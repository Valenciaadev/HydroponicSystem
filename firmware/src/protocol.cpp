#include "hydrobox/firmware/protocol.hpp"

#include <algorithm>
#include <array>
#include <cctype>
#include <iomanip>
#include <limits>
#include <set>
#include <sstream>
#include <utility>

namespace hydrobox::firmware {
namespace {

const std::set<std::string> kTypes = {
    "ACK",       "CAPABILITY", "CAPS_END", "COMMAND",
    "ERROR",     "HEARTBEAT",  "HELLO",    "QUERY",
    "READY",     "SESSION",    "STATE",    "TELEMETRY",
};

[[noreturn]] void fail(const std::string& code, const std::string& detail) {
  throw ProtocolError(code, detail);
}

std::vector<std::string> split(const std::string& value, char delimiter) {
  std::vector<std::string> parts;
  std::size_t start = 0;
  while (true) {
    const auto end = value.find(delimiter, start);
    parts.push_back(value.substr(start, end - start));
    if (end == std::string::npos) return parts;
    start = end + 1;
  }
}

bool isType(const std::string& value) {
  if (value.empty() || value.size() > 32 || value.front() < 'A' || value.front() > 'Z') {
    return false;
  }
  return std::all_of(value.begin() + 1, value.end(), [](unsigned char character) {
    return (character >= 'A' && character <= 'Z') ||
           (character >= '0' && character <= '9') || character == '_';
  });
}

bool isFieldName(const std::string& value) {
  if (value.empty() || value.size() > 32 || value.front() < 'a' || value.front() > 'z') {
    return false;
  }
  return std::all_of(value.begin() + 1, value.end(), [](unsigned char character) {
    return (character >= 'a' && character <= 'z') ||
           (character >= '0' && character <= '9') || character == '_';
  });
}

bool isFieldValue(const std::string& value) {
  if (value.empty() || value.size() > 160) return false;
  const std::string punctuation = "._,:+/@-";
  return std::all_of(value.begin(), value.end(), [&](unsigned char character) {
    return character <= 0x7F &&
           (std::isalnum(character) != 0 || punctuation.find(character) != std::string::npos);
  });
}

std::uint32_t unsignedValue(const std::string& text, const std::string& field,
                            std::uint32_t minimum = 0,
                            std::uint32_t maximum = std::numeric_limits<std::uint32_t>::max()) {
  if (text.empty() || !std::all_of(text.begin(), text.end(), [](unsigned char c) {
        return std::isdigit(c) != 0;
      })) {
    fail("INVALID_VALUE", field);
  }
  unsigned long long value = 0;
  try {
    value = std::stoull(text);
  } catch (const std::exception&) {
    fail("INVALID_VALUE", field);
  }
  if (value < minimum || value > maximum) fail("INVALID_VALUE", field);
  return static_cast<std::uint32_t>(value);
}

const std::string& required(const Frame& frame, const std::string& name) {
  const auto item = frame.fields.find(name);
  if (item == frame.fields.end()) fail("MISSING_FIELD", name);
  return item->second;
}

void only(const Frame& frame, const std::set<std::string>& allowed) {
  for (const auto& [name, value] : frame.fields) {
    (void)value;
    if (allowed.find(name) == allowed.end() && name.rfind("x_", 0) != 0) {
      fail("UNEXPECTED_FIELD", name);
    }
  }
}

void equalsOneOf(const Frame& frame, const std::string& name,
                 const std::set<std::string>& values) {
  const auto& value = required(frame, name);
  if (values.find(value) == values.end()) fail("INVALID_VALUE", name);
}

bool isLowerHex(const std::string& value, std::size_t length) {
  return value.size() == length && std::all_of(value.begin(), value.end(), [](unsigned char c) {
    return std::isdigit(c) != 0 || (c >= 'a' && c <= 'f');
  });
}

bool isUuid(const std::string& value) {
  if (value.size() != 36 || value[8] != '-' || value[13] != '-' || value[18] != '-' ||
      value[23] != '-' || value[14] < '1' || value[14] > '5' ||
      std::string("89ab").find(value[19]) == std::string::npos) {
    return false;
  }
  for (std::size_t index = 0; index < value.size(); ++index) {
    if (index == 8 || index == 13 || index == 18 || index == 23) continue;
    const unsigned char c = static_cast<unsigned char>(value[index]);
    if (!(std::isdigit(c) != 0 || (c >= 'a' && c <= 'f'))) return false;
  }
  return true;
}

void sessionFields(const Frame& frame) {
  if (!isUuid(required(frame, "edge_session"))) fail("INVALID_VALUE", "edge_session");
  if (!isLowerHex(required(frame, "boot_id"), 16)) fail("INVALID_VALUE", "boot_id");
}

std::string hex4(std::uint16_t value) {
  std::ostringstream output;
  output << std::uppercase << std::hex << std::setw(4) << std::setfill('0') << value;
  return output.str();
}

}  // namespace

ProtocolError::ProtocolError(std::string code, std::string detail)
    : std::runtime_error(code + ": " + detail), code_(std::move(code)) {}

const std::string& ProtocolError::code() const noexcept { return code_; }

std::uint16_t ProtocolV1::crc16(const std::string& bytes) noexcept {
  std::uint16_t crc = 0xFFFF;
  for (const unsigned char byte : bytes) {
    crc ^= static_cast<std::uint16_t>(byte) << 8;
    for (int bit = 0; bit < 8; ++bit) {
      crc = (crc & 0x8000) != 0 ? static_cast<std::uint16_t>((crc << 1) ^ 0x1021)
                               : static_cast<std::uint16_t>(crc << 1);
    }
  }
  return crc;
}

std::string ProtocolV1::encode(const Frame& frame) {
  if (!isType(frame.type)) fail("BAD_TYPE", frame.type);
  if (kTypes.find(frame.type) == kTypes.end()) fail("UNSUPPORTED_TYPE", frame.type);
  std::ostringstream body;
  body << "HBX|1|" << frame.type << "|seq=" << frame.seq;
  for (const auto& [name, value] : frame.fields) {
    if (name == "seq" || name == "crc" || !isFieldName(name)) fail("BAD_FIELD", name);
    if (!isFieldValue(value)) fail("INVALID_VALUE", name);
    body << '|' << name << '=' << value;
  }
  const auto body_text = body.str();
  const auto wire = body_text + "|crc=" + hex4(crc16(body_text)) + "\n";
  if (wire.size() > kMaxFrameBytes) fail("FRAME_TOO_LONG", std::to_string(wire.size()));
  return wire;
}

Frame ProtocolV1::decode(const std::string& wire) {
  if (wire.size() > kMaxFrameBytes) fail("FRAME_TOO_LONG", std::to_string(wire.size()));
  if (wire.empty() || wire.back() != '\n') fail("TRUNCATED_FRAME", "missing LF");
  std::string content = wire.substr(0, wire.size() - 1);
  if (!content.empty() && content.back() == '\r') content.pop_back();
  if (!std::all_of(content.begin(), content.end(), [](unsigned char c) { return c <= 0x7F; })) {
    fail("NON_ASCII", "frame");
  }
  const auto segments = split(content, '|');
  if (segments.size() < 5 || segments[0] != "HBX") fail("BAD_SYNTAX", "marker/segments");
  if (segments[1] != "1") fail("UNSUPPORTED_VERSION", segments[1]);
  if (!isType(segments[2])) fail("BAD_TYPE", segments[2]);
  if (kTypes.find(segments[2]) == kTypes.end()) fail("UNSUPPORTED_TYPE", segments[2]);

  const auto& crc_field = segments.back();
  if (crc_field.size() != 8 || crc_field.rfind("crc=", 0) != 0 ||
      !std::all_of(crc_field.begin() + 4, crc_field.end(), [](unsigned char c) {
        return std::isdigit(c) != 0 || (c >= 'A' && c <= 'F');
      })) {
    fail("BAD_SYNTAX", "crc field");
  }
  const auto crc_offset = content.rfind("|crc=");
  if (crc_offset == std::string::npos || hex4(crc16(content.substr(0, crc_offset))) != crc_field.substr(4)) {
    fail("BAD_CRC", crc_field.substr(4));
  }

  Frame frame{segments[2], 0, {}};
  std::vector<std::string> order;
  bool sequence_seen = false;
  for (std::size_t index = 3; index + 1 < segments.size(); ++index) {
    const auto separator = segments[index].find('=');
    if (separator == std::string::npos || separator == 0 ||
        segments[index].find('=', separator + 1) != std::string::npos) {
      fail("BAD_SYNTAX", "field");
    }
    const auto name = segments[index].substr(0, separator);
    const auto value = segments[index].substr(separator + 1);
    if (name == "seq") {
      if (sequence_seen || index != 3) fail(sequence_seen ? "DUPLICATE_FIELD" : "NON_CANONICAL", "seq");
      frame.seq = unsignedValue(value, "seq");
      sequence_seen = true;
      continue;
    }
    if (!isFieldName(name) || name == "crc") fail("BAD_FIELD", name);
    if (!isFieldValue(value)) fail("INVALID_VALUE", name);
    if (!frame.fields.emplace(name, value).second) fail("DUPLICATE_FIELD", name);
    order.push_back(name);
  }
  if (!sequence_seen) fail("MISSING_FIELD", "seq");
  if (!std::is_sorted(order.begin(), order.end())) fail("NON_CANONICAL", "field order");
  return frame;
}

Frame ProtocolV1::decodeInbound(const std::string& wire) {
  auto frame = decode(wire);
  validateInbound(frame);
  return frame;
}

void ProtocolV1::validateInbound(const Frame& frame) {
  if (frame.type == "HELLO") {
    const std::set<std::string> fields = {"edge_session", "heartbeat_ms", "max_frame", "versions"};
    for (const auto& field : fields) required(frame, field);
    only(frame, fields);
    if (!isUuid(required(frame, "edge_session"))) fail("INVALID_VALUE", "edge_session");
    unsignedValue(required(frame, "heartbeat_ms"), "heartbeat_ms", 250, 60000);
    unsignedValue(required(frame, "max_frame"), "max_frame", 128, 512);
    if (required(frame, "versions") != "1") fail("UNSUPPORTED_VERSION", "versions");
    return;
  }
  if (frame.type == "SESSION") {
    const std::set<std::string> fields = {"action", "boot_id", "edge_session"};
    for (const auto& field : fields) required(frame, field);
    only(frame, fields);
    sessionFields(frame);
    equalsOneOf(frame, "action", {"activate"});
    return;
  }
  if (frame.type == "HEARTBEAT") {
    const std::set<std::string> fields = {"boot_id", "edge_session", "queue_depth", "role", "safety", "uptime_ms"};
    for (const auto& field : {"boot_id", "edge_session", "role", "safety", "uptime_ms"}) required(frame, field);
    only(frame, fields);
    sessionFields(frame);
    equalsOneOf(frame, "role", {"edge"});
    equalsOneOf(frame, "safety", {"armed", "safe"});
    unsignedValue(required(frame, "uptime_ms"), "uptime_ms");
    if (frame.fields.count("queue_depth")) unsignedValue(required(frame, "queue_depth"), "queue_depth", 0, 65535);
    return;
  }
  if (frame.type == "COMMAND") {
    const std::set<std::string> fields = {"actuator_key", "boot_id", "command_uuid", "duration_ms", "edge_session", "expires_uptime_ms", "operation", "state"};
    for (const auto& field : {"boot_id", "command_uuid", "edge_session", "expires_uptime_ms", "operation"}) required(frame, field);
    only(frame, fields);
    sessionFields(frame);
    if (!isUuid(required(frame, "command_uuid"))) fail("INVALID_VALUE", "command_uuid");
    equalsOneOf(frame, "operation", {"all_off", "run_for", "set_state"});
    unsignedValue(required(frame, "expires_uptime_ms"), "expires_uptime_ms");
    const auto operation = required(frame, "operation");
    if (operation == "all_off") {
      for (const auto& forbidden : {"actuator_key", "duration_ms", "state"}) {
        if (frame.fields.count(forbidden)) fail("UNEXPECTED_FIELD", forbidden);
      }
    } else {
      const auto actuator = required(frame, "actuator_key");
      if (!isFieldName(actuator)) fail("INVALID_VALUE", "actuator_key");
      if (operation == "run_for") {
        unsignedValue(required(frame, "duration_ms"), "duration_ms", 1, 86400000);
        if (frame.fields.count("state")) fail("UNEXPECTED_FIELD", "state");
      } else {
        equalsOneOf(frame, "state", {"0", "1"});
        if (frame.fields.count("duration_ms")) fail("UNEXPECTED_FIELD", "duration_ms");
      }
    }
    return;
  }
  if (frame.type == "QUERY") {
    const std::set<std::string> fields = {"boot_id", "command_uuid", "edge_session", "target"};
    for (const auto& field : {"boot_id", "edge_session", "target"}) required(frame, field);
    only(frame, fields);
    sessionFields(frame);
    equalsOneOf(frame, "target", {"command", "states"});
    if (required(frame, "target") == "command") {
      if (!isUuid(required(frame, "command_uuid"))) fail("INVALID_VALUE", "command_uuid");
    } else if (frame.fields.count("command_uuid")) {
      fail("UNEXPECTED_FIELD", "command_uuid");
    }
    return;
  }
  fail("UNSUPPORTED_TYPE", frame.type);
}

std::vector<DecodeEvent> StreamDecoder::feed(const std::string& bytes) {
  std::vector<DecodeEvent> events;
  for (const char character : bytes) {
    if (discarding_) {
      if (character == '\n') discarding_ = false;
      continue;
    }
    buffer_.push_back(character);
    if (buffer_.size() > kMaxFrameBytes) {
      buffer_.clear();
      discarding_ = character != '\n';
      events.push_back({false, {}, "FRAME_TOO_LONG"});
      continue;
    }
    if (character != '\n') continue;
    try {
      events.push_back({true, ProtocolV1::decodeInbound(buffer_), {}});
    } catch (const ProtocolError& error) {
      events.push_back({false, {}, error.code()});
    }
    buffer_.clear();
  }
  return events;
}

void StreamDecoder::reset() noexcept {
  buffer_.clear();
  discarding_ = false;
}

}  // namespace hydrobox::firmware
