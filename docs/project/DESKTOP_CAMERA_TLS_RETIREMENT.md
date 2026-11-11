# Camera HTTPS verification and TLS retirement

Local candidate, not deployed. The installed handoff fix removes a reproducible
false zero-viewer state; owner still reports intermittent video/LED cuts. A new
180-second metadata-only trace recorded one V4L2 close pair, preceded by a
233.97ms HTTPS exchange. This correlation does not establish its complete cause.

Code audit: HttpsLocalCameraVerifier fully validates the bounded HTTP/JSON
permission response, then awaits TLS wait_closed for up to100ms in the same
250ms verification operation. A slow close-notify can therefore discard an
otherwise timely validated response. Reproduce this separately with a held
TLS shutdown before changing production behavior.

Proposed implementation: call close immediately, retire that writer in an
owned bounded cleanup task, and return only the fully validated permission.
Keep the250ms verification deadline, original monotonic lease budget, scopes,
origin/TLS verification, error/cancellation behavior and1000ms maximum intact.
No cached permission, retry, redirect, pooled connection or timeout increase.
Bound cleanup concurrency; abort a transport whose shutdown does not finish
within100ms. Component close must cancel requests and drain owned cleanup.

Test valid response with held shutdown, invalid/truncated response, request
cancellation, transport shutdown timeout and bounded cleanup before publication.
Installation and physical acceptance require their own exact-source plan/CI.

## Implemented and verified locally — 11 November 2026

Regression fails against the original code: TimeoutError while a complete valid
response waits for the peer's TLS shutdown. Final local implementation calls
close immediately, keeps an owned cleanup task, aborts stalled shutdown at100ms,
and drains cleanup on component close. At most four combined request/retirement
slots are admitted; the fifth fails before opening another socket. It never
extends the verified permission or waits for retirement to return a response.

Final Windows19 tests PASS1.295s; final Linux41 tests PASS9.287s, including19
unit cases, real TLS and real Unix MEDIA streams. The mixed-bound test holds
three retiring connections and one response in progress, then proves that no
fifth socket is opened.
The negative regression log is camera-tls-retirement-red-final.log; final native
logs camera-tls-retirement-{win,linux}-final.log in private workspace artifacts.
An initial Windows sandbox execution was held before test output; only its own
processes13492/2676 were stopped, then the explicit regression ran normally.
The interrupted execution is not a test pass.

No new install yet. A180s metadata trace of installed camera9610 found343HTTPS
connections and one V4L2 close pair at87.597/87.610s; nearest prior HTTPS233.97ms.
The trace finished and detached. This motivates the cleanup change but does not
prove that every remaining physical cut has the same cause. Core798 untouched.
