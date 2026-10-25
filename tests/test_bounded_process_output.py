"""Timeouts must retain child diagnostics instead of hiding the failing stage."""

import os
from pathlib import Path
from queue import Empty, Queue
import shutil
import subprocess
import sys
import tempfile
from threading import Thread
from time import monotonic
import unittest


ROOT = Path(__file__).resolve().parents[1]
PWSH = os.environ.get("HYDROBOX_TEST_PWSH") or shutil.which("pwsh")
HARNESS = r"""
param([string]$Source, [string]$Root, [string]$Python, [string]$Mode, [string]$ReleaseFile)
$ErrorActionPreference = 'Stop'
$repoRoot = $Root
$results = [System.Collections.Generic.List[object]]::new()
$completedSteps = 0
. (Join-Path $Root 'scripts/lib/process-output.ps1')
$ast = [System.Management.Automation.Language.Parser]::ParseFile($Source, [ref]$null, [ref]$null)
$function = $ast.Find({param($node)
    $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and
    $node.Name -eq 'Invoke-BoundedProcess'
}, $true)
if ($null -eq $function) { throw 'Missing existing process runner.' }
Invoke-Expression $function.Extent.Text
$code = 'import sys,time; print("child-stdout",flush=True); print("child-stderr",file=sys.stderr,flush=True); '
if ($Mode -eq 'timeout') { $code += 'time.sleep(10)' }
elseif ($Mode -eq 'failure') { $code += 'sys.exit(7)' }
elseif ($Mode -eq 'hold') { $code += "`nfrom pathlib import Path`nwhile not Path(sys.argv[1]).exists(): time.sleep(0.01)" }
elseif ($Mode -eq 'flood') { $code += "`nwhile True: print('child-stdout',flush=True); print('child-stderr',file=sys.stderr,flush=True)" }
$probeTimeout = if ($Mode -in @('timeout', 'flood')) { 1 } else { 5 }
$arguments = @{Name='diagnostic probe';FilePath=$Python;Arguments=@('-u','-c',$code);TimeoutSeconds=$probeTimeout}
if ($Mode -eq 'hold') { $arguments.Arguments += $ReleaseFile }
if ($Source.EndsWith('verify-ecosystem-integration.ps1')) { $arguments.WorkingDirectory = $Root }
try {
    Invoke-BoundedProcess @arguments
    if ($Mode -notin @('success', 'hold')) { throw 'Probe unexpectedly passed.' }
    if ($Source.EndsWith('verify-ecosystem-integration.ps1')) {
        if ($results.Count -ne 1 -or $results[0].outcome -ne 'passed') { throw 'Wrong success evidence.' }
    } elseif ($completedSteps -ne 1) { throw 'Wrong completed-step count.' }
    Write-Output 'PROBE_SUCCESS'
} catch {
    if ($Mode -in @('success', 'hold')) { throw }
    $expected = if ($Mode -in @('timeout', 'flood')) { 'exceeded its 1 second timeout' } else { 'failed with exit code 7' }
    if (-not $_.Exception.Message.Contains($expected)) { throw }
    if ($Source.EndsWith('verify-ecosystem-integration.ps1')) {
        if ($results.Count -ne 1 -or $results[0].outcome -ne 'failed') { throw 'Wrong failure evidence.' }
    } elseif ($completedSteps -ne 0) { throw 'Failure counted as success.' }
    Write-Output 'PROBE_EXPECTED_FAILURE'
}
"""


@unittest.skipUnless(PWSH, "PowerShell process-runner verification requires pwsh")
class BoundedProcessOutputTests(unittest.TestCase):
    def test_diagnostics_arrive_while_child_is_still_waiting_for_release(self):
        with tempfile.TemporaryDirectory() as directory:
            harness = Path(directory) / "runner.ps1"
            harness.write_text(HARNESS, encoding="utf-8")
            for name in ("verify-ecosystem-integration.ps1", "verify-contract-simulation.ps1"):
                with self.subTest(script=name):
                    release = Path(directory) / (name + ".release")
                    process = subprocess.Popen(
                        [PWSH, "-NoLogo", "-NoProfile", "-File", str(harness),
                         "-Source", str(ROOT / "scripts" / name), "-Root", str(ROOT),
                         "-Python", sys.executable, "-Mode", "hold", "-ReleaseFile", str(release)],
                        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                    )
                    lines = Queue()

                    def read(stream):
                        for line in stream:
                            lines.put(line.strip())

                    readers = [Thread(target=read, args=(stream,), daemon=True)
                               for stream in (process.stdout, process.stderr)]
                    for reader in readers:
                        reader.start()
                    seen = set()
                    deadline = monotonic() + 3
                    try:
                        while not {"child-stdout", "child-stderr"}.issubset(seen):
                            remaining = deadline - monotonic()
                            if remaining <= 0:
                                break
                            try:
                                seen.add(lines.get(timeout=remaining))
                            except Empty:
                                break
                        self.assertTrue({"child-stdout", "child-stderr"}.issubset(seen), seen)
                        self.assertIsNone(process.poll(), "Child must still be awaiting release")
                    finally:
                        release.write_text("release", encoding="ascii")
                        process.wait(timeout=8)
                        for reader in readers:
                            reader.join(timeout=2)
                            self.assertFalse(reader.is_alive(), "Diagnostic reader leaked")
                        process.stdout.close()
                        process.stderr.close()
                    self.assertEqual(process.returncode, 0)

    def test_success_failure_and_timeout_preserve_both_streams_and_failure_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            harness = Path(directory) / "runner.ps1"
            harness.write_text(HARNESS, encoding="utf-8")
            for name in ("verify-ecosystem-integration.ps1", "verify-contract-simulation.ps1"):
                for mode in ("success", "failure", "timeout", "flood"):
                    with self.subTest(script=name, mode=mode):
                        result = subprocess.run(
                            [PWSH, "-NoLogo", "-NoProfile", "-File", str(harness),
                             "-Source", str(ROOT / "scripts" / name), "-Root", str(ROOT),
                             "-Python", sys.executable, "-Mode", mode],
                            capture_output=True, text=True, timeout=15,
                        )
                        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                        self.assertIn("child-stdout", result.stdout)
                        self.assertIn("child-stderr", result.stderr)
                        expected = "PROBE_SUCCESS" if mode == "success" else "PROBE_EXPECTED_FAILURE"
                        self.assertIn(expected, result.stdout)


if __name__ == "__main__":
    unittest.main()
