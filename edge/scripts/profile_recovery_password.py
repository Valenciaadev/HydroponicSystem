"""Opt-in synthetic KDF probe; no credentials, files, network or Edge startup.

This is NOT an authentication implementation or an automatic profile selector.
Run with the target's Python 3.10 before accepting its resource budget.
"""

from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import hashlib
import hmac
import json
import platform
import secrets
import ssl
import statistics
import time
from typing import Callable


@dataclass(frozen=True)
class Candidate:
    name: str
    n: int
    r: int
    p: int
    maxmem: int


# Two OWASP alternatives, not a silent downgrade or a product default.
CANDIDATES = (
    Candidate("scrypt-128m", 2**17, 8, 1, 192 * 1024**2),
    Candidate("scrypt-64m", 2**16, 8, 2, 96 * 1024**2),
)
_SYNTHETIC = b"HydroBox synthetic resource probe - NOT a credential"
_SAMPLES = 5
_PERIOD_SECONDS = 0.01


def _derive(candidate: Candidate, password: bytes, salt: bytes) -> bytes:
    return hashlib.scrypt(
        password, salt=salt, n=candidate.n, r=candidate.r, p=candidate.p,
        maxmem=candidate.maxmem, dklen=32,
    )


async def measure(
    candidate: Candidate,
    executor: ThreadPoolExecutor,
    derive: Callable[[Candidate, bytes, bytes], bytes] = _derive,
) -> dict[str, object]:
    """Measure serial derivations off-loop; report scheduling, NOT hardware safety."""
    salt = secrets.token_bytes(16)
    durations: list[float] = []
    lateness: list[float] = []
    loop = asyncio.get_running_loop()
    # One worker, with only one submitted operation at any time. No login queue.
    started = time.perf_counter()
    reference = await loop.run_in_executor(executor, derive, candidate, _SYNTHETIC, salt)
    warmup_ms = (time.perf_counter() - started) * 1000
    for _ in range(_SAMPLES):
        started = time.perf_counter()
        pending = loop.run_in_executor(executor, derive, candidate, _SYNTHETIC, salt)
        while not pending.done():
            scheduled = loop.time() + _PERIOD_SECONDS
            await asyncio.sleep(_PERIOD_SECONDS)
            lateness.append(max(0.0, loop.time() - scheduled) * 1000)
        result = await pending
        durations.append((time.perf_counter() - started) * 1000)
        if not hmac.compare_digest(reference, result):
            raise ValueError("inconsistent synthetic derivation")
    different = await loop.run_in_executor(
        executor, derive, candidate, _SYNTHETIC + b"different", salt,
    )
    if hmac.compare_digest(reference, different):
        raise ValueError("synthetic negative control failed")
    return {
        "candidate": candidate.name,
        "n": candidate.n, "r": candidate.r, "p": candidate.p,
        "salt_bytes": len(salt), "derived_bytes": len(reference),
        "estimated_working_mib": 128 * candidate.n * candidate.r // 1024**2,
        "openssl_maxmem_mib": candidate.maxmem // 1024**2,
        "samples": len(durations),
        "warmup_ms": round(warmup_ms, 3),
        "median_ms": round(statistics.median(durations), 3),
        "max_ms": round(max(durations), 3),
        "synthetic_loop_ticks": len(lateness),
        "synthetic_loop_max_lateness_ms": round(max(lateness, default=0.0), 3),
        "negative_control": "pass",
    }


async def probe() -> dict[str, object]:
    with ThreadPoolExecutor(max_workers=1, thread_name_prefix="synthetic-kdf") as executor:
        results = [await measure(candidate, executor) for candidate in CANDIDATES]
    return {
        "purpose": "synthetic-resource-probe-only",
        "python": platform.python_version(),
        "system": platform.system(), "machine": platform.machine(),
        "openssl": ssl.OPENSSL_VERSION,
        "not_jetson_acceptance": True,
        "memory_is_estimate_not_measured_rss": True,
        "results": results,
    }


def main() -> int:
    try:
        result = asyncio.run(probe())
    except (AttributeError, ValueError, RuntimeError, MemoryError, OSError):
        # Do not echo arguments or interpreter/OpenSSL exceptions.
        print(json.dumps({"status": "probe-failed", "no_fallback": True}))
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
