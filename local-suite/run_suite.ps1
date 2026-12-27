# run_suite.ps1 [-Quick | -Full] [-Rom PATH] [-Base PATH] [-NoPause]
# Thin wrapper: converts the Windows paths with wslpath and runs run_suite.sh inside WSL.
param(
    [switch]$Quick,
    [switch]$Full,
    [string]$Rom,
    [string]$Base,
    [switch]$NoPause
)
$ErrorActionPreference = 'Stop'

function ConvertTo-WslPath([string]$Path) {
    # forward slashes: wsl.exe would eat backslashes
    $full = (Resolve-Path -LiteralPath $Path).ProviderPath -replace '\\', '/'
    $out = & wsl.exe -e wslpath -a $full
    if ($LASTEXITCODE -ne 0 -or -not $out) { throw "wslpath failed for: $Path" }
    return ([string]$out).Trim()
}

$code = 2
try {
    if ($Quick -and $Full) { throw 'Use -Quick or -Full, not both.' }
    if (-not (Get-Command wsl.exe -ErrorAction SilentlyContinue)) { throw 'wsl.exe not found: WSL2 with Ubuntu is required.' }
    $script = ConvertTo-WslPath (Join-Path $PSScriptRoot 'run_suite.sh')
    $mode = '--quick'
    if ($Full) { $mode = '--full' }
    $argList = @($script, $mode)
    if ($Rom)  { $argList += @('--rom',  (ConvertTo-WslPath $Rom)) }
    if ($Base) { $argList += @('--base', (ConvertTo-WslPath $Base)) }
    & wsl.exe -e bash @argList
    $code = $LASTEXITCODE
    Write-Host ''
    if ($code -eq 0) { Write-Host 'Suite finished: no new failures.' -ForegroundColor Green }
    elseif ($code -eq 1) { Write-Host 'Suite finished: NEW FAILURES, see the summary above.' -ForegroundColor Red }
    else { Write-Host "Suite did not run (exit code $code)." -ForegroundColor Yellow }
}
catch {
    Write-Host "run_suite.ps1: $_" -ForegroundColor Red
}
if (-not $NoPause) { [void](Read-Host 'Press Enter to close') }
exit $code
