# Forward redirected child streams on the calling thread. No PowerShell event
# callbacks/runspaces, extra worker, or unbounded wait for inherited pipe EOF.
function Wait-ProcessWithOutput {
    param(
        [Parameter(Mandatory = $true)][System.Diagnostics.Process]$Process,
        [Parameter(Mandatory = $true)][int]$TimeoutSeconds
    )

    $streams = @(
        @{ Reader = $Process.StandardOutput; Writer = [Console]::Out; Closed = $false; Pending = $Process.StandardOutput.ReadLineAsync() },
        @{ Reader = $Process.StandardError; Writer = [Console]::Error; Closed = $false; Pending = $Process.StandardError.ReadLineAsync() }
    )
    $clock = [System.Diagnostics.Stopwatch]::StartNew()
    $timedOut = $false
    $cleanupClock = $null
    while ($true) {
        foreach ($stream in $streams) {
            $lineBudget = 64
            while (-not $stream.Closed -and $stream.Pending.IsCompleted -and $lineBudget -gt 0) {
                $lineBudget--
                try { $line = $stream.Pending.GetAwaiter().GetResult() }
                catch {
                    if (-not $timedOut) { throw }
                    $stream.Closed = $true
                    break
                }
                if ($null -eq $line) { $stream.Closed = $true; break }
                $stream.Writer.WriteLine($line)
                $stream.Pending = $stream.Reader.ReadLineAsync()
            }
        }
        if ($Process.HasExited -and $streams[0].Closed -and $streams[1].Closed) {
            return (-not $timedOut)
        }
        if (-not $timedOut -and $clock.Elapsed.TotalSeconds -ge $TimeoutSeconds) {
            $timedOut = $true
            try {
                if (-not $Process.HasExited) { $Process.Kill($true); $Process.WaitForExit() }
            } catch { Write-Warning "Could not stop the timed-out child process: $_" }
            $cleanupClock = [System.Diagnostics.Stopwatch]::StartNew()
        }
        if ($timedOut -and $cleanupClock.Elapsed.TotalSeconds -ge 5) {
            Write-Warning 'Timed-out child output did not close during cleanup.'
            return $false
        }
        Start-Sleep -Milliseconds 10
    }
}
