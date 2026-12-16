param([string]$f)
$p = Join-Path "C:\mmwatch" $f
$t = [IO.File]::ReadAllText($p, [Text.Encoding]::GetEncoding(1251))
[IO.File]::WriteAllText($p, $t, (New-Object Text.UTF8Encoding($false)))
Write-Host "fixed:" $p
