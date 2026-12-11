#requires -Version 7.0
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Python,
    [Parameter(Mandatory)][ValidateSet('arm64','x64')][string]$Architecture
)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
& $Python -I (Join-Path $PSScriptRoot 'feasibility.py') --native --architecture $Architecture
if ($LASTEXITCODE -ne 0) { throw 'Native interpreter/OS preflight failed; no emulation fallback' }
& $Python -B -m unittest discover -s $PSScriptRoot -p test_feasibility.py -v
if ($LASTEXITCODE -ne 0) { throw 'Feasibility guard tests failed' }
$run = Join-Path $PSScriptRoot ('output/native-' + $Architecture + '-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $run | Out-Null
& $Python -m venv (Join-Path $run 'venv')
if ($LASTEXITCODE -ne 0) { throw 'Venv creation failed' }
$pythonExe = Join-Path $run 'venv/Scripts/python.exe'
& $pythonExe -I -m pip install --only-binary=:all: --require-hashes -r (Join-Path $PSScriptRoot "requirements-$Architecture.lock")
if ($LASTEXITCODE -ne 0) { throw 'Hash-pinned binary dependency installation failed; no source fallback' }
& $pythonExe -I -m pip check
if ($LASTEXITCODE -ne 0) { throw 'Dependency check failed' }
$env:PLAYWRIGHT_BROWSERS_PATH = Join-Path $run 'downloaded-browsers'
if ($Architecture -eq 'x64') {
    & $pythonExe -I -m playwright install chromium --no-shell
    if ($LASTEXITCODE -ne 0) { throw 'Pinned x64 browser download failed' }
}
& $pythonExe -I (Join-Path $PSScriptRoot 'prepare_browser.py') --architecture $Architecture --run $run
if ($LASTEXITCODE -ne 0) { throw 'Native browser preparation failed' }
$browser = Join-Path $run 'browser'
$env:QT_QPA_PLATFORM = 'offscreen'
function Invoke-Fixture([string]$File, [string[]]$Arguments, [string]$Name) {
    $start = [Diagnostics.ProcessStartInfo]::new($File)
    $start.UseShellExecute = $false
    foreach ($arg in $Arguments) { $start.ArgumentList.Add($arg) }
    $process = [Diagnostics.Process]::Start($start)
    try {
        if (-not $process.WaitForExit(120000)) {
            $process.Kill($true); $process.WaitForExit()
            throw "$Name timed out; terminated only this fixture's process tree"
        }
        if ($process.ExitCode -ne 0) { throw "$Name failed with exit $($process.ExitCode). Preserve $run" }
    } finally { $process.Dispose() }
}
# No application source paths, production configuration or secret inputs.
Invoke-Fixture $pythonExe @('-B', (Join-Path $PSScriptRoot 'runtime_probe.py'), '--architecture', $Architecture, '--browser', $browser, '--report', (Join-Path $run 'source-runtime.json')) 'Source fixture'
& $pythonExe -I -m PyInstaller --noconfirm --clean --onedir --name NativeFeasibility --distpath (Join-Path $run 'dist') --workpath (Join-Path $run 'build') --specpath $run --paths $PSScriptRoot --collect-all playwright --add-data ($browser + ';browser') (Join-Path $PSScriptRoot 'runtime_probe.py')
if ($LASTEXITCODE -ne 0) { throw 'Isolated frozen build failed' }
$bundle = Join-Path $run 'dist/NativeFeasibility'
& $pythonExe -I (Join-Path $PSScriptRoot 'feasibility.py') --verify-tree $bundle --architecture $Architecture
if ($LASTEXITCODE -ne 0) { throw 'Foreign architecture in bundle; no fallback' }
Invoke-Fixture (Join-Path $bundle 'NativeFeasibility.exe') @('--architecture', $Architecture, '--report', (Join-Path $run 'frozen-runtime.json')) 'Frozen fixture'
& $pythonExe -I (Join-Path $PSScriptRoot 'package_evidence.py') --run $run --architecture $Architecture
if ($LASTEXITCODE -ne 0) { throw 'Evidence packaging failed' }
Write-Output "Retained evidence: $run"
