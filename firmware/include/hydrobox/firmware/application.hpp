#pragma once

#include <cstdint>
#include <string>
#include <vector>

#include "hydrobox/firmware/protocol.hpp"
#include "hydrobox/firmware/runtime.hpp"

namespace hydrobox::firmware {

class ClockPort {
 public:
  virtual ~ClockPort() = default;
  virtual std::uint32_t uptimeMs() const = 0;
};

class WirePort {
 public:
  virtual ~WirePort() = default;
  virtual bool write(const std::string& wire) = 0;
};

class FirmwareApplication final {
 public:
  FirmwareApplication(FirmwareRuntime& runtime, ClockPort& clock, WirePort& wire);

  bool setup();
  void receive(const std::string& bytes);
  void poll();
  bool transportHealthy() const noexcept;

 private:
  FirmwareRuntime& runtime_;
  ClockPort& clock_;
  WirePort& wire_;
  StreamDecoder decoder_;
  bool transport_healthy_{true};

  void publish(const std::vector<Frame>& frames);
};

}  // namespace hydrobox::firmware
