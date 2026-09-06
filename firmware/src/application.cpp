#include "hydrobox/firmware/application.hpp"

namespace hydrobox::firmware {

FirmwareApplication::FirmwareApplication(FirmwareRuntime& runtime, ClockPort& clock,
                                         WirePort& wire)
    : runtime_(runtime), clock_(clock), wire_(wire) {}

bool FirmwareApplication::setup() {
  decoder_.reset();
  transport_healthy_ = true;
  return runtime_.initialize();
}

void FirmwareApplication::receive(const std::string& bytes) {
  const auto decoded = decoder_.feed(bytes);
  for (const auto& event : decoded) {
    if (event.valid) {
      publish(runtime_.handle(event.frame, clock_.uptimeMs()));
    } else {
      publish(runtime_.protocolFailure(event.error_code, clock_.uptimeMs()));
    }
  }
}

void FirmwareApplication::poll() { publish(runtime_.tick(clock_.uptimeMs())); }

bool FirmwareApplication::transportHealthy() const noexcept { return transport_healthy_; }

void FirmwareApplication::publish(const std::vector<Frame>& frames) {
  for (const auto& frame : frames) {
    if (!wire_.write(ProtocolV1::encode(frame))) {
      transport_healthy_ = false;
      runtime_.linkFailure(clock_.uptimeMs());
      break;
    }
  }
}

}  // namespace hydrobox::firmware
