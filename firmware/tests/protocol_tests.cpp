#include "hydrobox/firmware/protocol.hpp"

#include <cstdlib>
#include <iostream>
#include <string>

#include "protocol_fixtures.generated.hpp"

using hydrobox::firmware::ProtocolError;
using hydrobox::firmware::ProtocolV1;
using hydrobox::firmware::StreamDecoder;

namespace {

int failures = 0;

void expect(bool condition, const std::string& message) {
  if (!condition) {
    ++failures;
    std::cerr << "FAIL: " << message << '\n';
  }
}

void testGoldenFixtures() {
  for (const auto& fixture : kValidFixtures) {
    try {
      const auto frame = ProtocolV1::decode(fixture.wire);
      expect(ProtocolV1::encode(frame) == fixture.wire,
             std::string(fixture.name) + " exact round-trip");
    } catch (const std::exception& error) {
      expect(false, std::string(fixture.name) + " raised " + error.what());
    }
  }
  for (const auto& fixture : kInvalidFixtures) {
    try {
      (void)ProtocolV1::decodeInbound(fixture.wire);
      expect(false, std::string(fixture.name) + " was accepted");
    } catch (const ProtocolError& error) {
      expect(error.code() == fixture.error,
             std::string(fixture.name) + " expected " + fixture.error + " got " + error.code());
    }
  }
}

void testStreamFragmentationAndCoalescing() {
  StreamDecoder decoder;
  const std::string first = kValidFixtures[0].wire;
  const std::string command = kValidFixtures[7].wire;
  auto events = decoder.feed(first.substr(0, 9));
  expect(events.empty(), "fragment does not emit an incomplete frame");
  events = decoder.feed(first.substr(9) + command);
  expect(events.size() == 2, "coalesced bytes emit both complete frames");
  expect(events.size() >= 2 && events[0].valid && events[0].frame.type == "HELLO",
         "first decoded stream frame is HELLO");
  expect(events.size() >= 2 && events[1].valid && events[1].frame.type == "COMMAND",
         "second decoded stream frame is COMMAND");
}

void testOverflowRecovery() {
  StreamDecoder decoder;
  auto events = decoder.feed(std::string(600, 'X'));
  expect(events.size() == 1 && !events[0].valid && events[0].error_code == "FRAME_TOO_LONG",
         "overflow emits one bounded error");
  events = decoder.feed("discarded\n" + std::string(kValidFixtures[0].wire));
  expect(events.size() == 1 && events[0].valid && events[0].frame.type == "HELLO",
         "decoder recovers at LF after overflow");
}

void testInvalidFrameDoesNotPoisonNextFrame() {
  StreamDecoder decoder;
  const auto events = decoder.feed(std::string(kInvalidFixtures[0].wire) + kValidFixtures[0].wire);
  expect(events.size() == 2, "bad and good coalesced frames both produce results");
  expect(events.size() >= 2 && !events[0].valid && events[0].error_code == "BAD_CRC",
         "first coalesced frame reports BAD_CRC");
  expect(events.size() >= 2 && events[1].valid, "valid frame after BAD_CRC is accepted");
}

}  // namespace

int main() {
  testGoldenFixtures();
  testStreamFragmentationAndCoalescing();
  testOverflowRecovery();
  testInvalidFrameDoesNotPoisonNextFrame();
  if (failures != 0) {
    std::cerr << failures << " firmware protocol assertion(s) failed\n";
    return EXIT_FAILURE;
  }
  std::cout << "firmware protocol tests passed: 15 valid + 7 invalid golden fixtures\n";
  return EXIT_SUCCESS;
}
