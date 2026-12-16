# MM Watch runner for Task Scheduler (ASCII-only file)
$dir = "C:\mmwatch"
$log = Join-Path $dir "run.log"
$enc = New-Object Text.UTF8Encoding($false)
[Console]::OutputEncoding = [Text.Encoding]::UTF8
Set-Location $dir

# --- log rotation: keep last 2 runs ---
$prev = Join-Path $dir "run.log.1"
if (Test-Path $prev) { Remove-Item $prev -Force }
if (Test-Path $log) { Move-Item $log $prev -Force }
# --------------------------------------

function Write-Log($msg) {
    $ts = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $line = "[$ts] $msg"
    [IO.File]::AppendAllText($log, $line + "`n", $enc)
    Write-Host $line
}

function Run-Py($script, $argsList) {
    Write-Log ("START " + $script)
    $all = @($script) + $argsList
    $output = & python @all 2>&1
    foreach ($o in $output) {
        $s = "$o"
        if ($s.Trim()) { Write-Log ("  " + $s) }
    }
    $code = $LASTEXITCODE
    Write-Log ("EXIT " + $script + " code " + $code)
    return $code
}

Write-Log "=== MM Watch run start ==="
$c1 = Run-Py "mmwatch.py" @("--pages", "3")
$c2 = Run-Py "sites.py" @()
$c3 = Run-Py "cupdate.py" @("--harvest")
$tail = " === done mm=" + $c1 + " sites=" + $c2
$tail = $tail + " harvest=" + $c3 + " ==="
Write-Log $tail
if ($c1 -ne 0 -or $c2 -ne 0 -or $c3 -ne 0) { exit 1 }
exit 0
