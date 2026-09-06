#pragma once

#include <cstdint>
#include <map>
#include <stdexcept>
#include <string>
#include <vector>

namespace hydrobox::firmware {

inline constexpr std::size_t kMaxFrameBytes = 512;

struct Frame {
  std::string type;
  std::uint32_t seq{};
  std::map<std::string, std::string> fields;
};

class ProtocolError final : public std::runtime_error {
 public:
  ProtocolError(std::string code, std::string detail);
  const std::string& code() const noexcept;

 private:
  std::string code_;
};

class ProtocolV1 final {
 public:
  static std::uint16_t crc16(const std::string& bytes) noexcept;
  static std::string encode(const Frame& frame);
  static Frame decode(const std::string& wire);
  static Frame decodeInbound(const std::string& wire);
  static void validateInbound(const Frame& frame);
};

struct DecodeEvent {
  bool valid{};
  Frame frame;
  std::string error_code;
};

class StreamDecoder final {
 public:
  std::vector<DecodeEvent> feed(const std::string& bytes);
  void reset() noexcept;

 private:
  std::string buffer_;
  bool discarding_{};
};

}  // namespace hydrobox::firmware
