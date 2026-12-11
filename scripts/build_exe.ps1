# Build standalone AgentRoomba.exe (PyInstaller) — no Python needed on target PC
[CmdletBinding()]
param(
    [switch]$Clean
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $Root

Write-Host "Building AgentRoomba.exe …" -ForegroundColor Cyan

python -m pip install -e .
if ($LASTEXITCODE -ne 0) { throw "pip install -e . failed" }
python -m pip install "pyinstaller>=6.0"
if ($LASTEXITCODE -ne 0) { throw "pip install pyinstaller failed" }

$dist = Join-Path $Root "dist"
$work = Join-Path $Root "build\pyi"
if ($Clean) {
    Remove-Item -Recurse -Force $dist, $work -ErrorAction SilentlyContinue
}

$launcher = Join-Path $Root "src\agent_roomba\launcher.py"
$srcPath = Join-Path $Root "src"

$pyiArgs = @(
    "--noconfirm",
    "--clean",
    "--onefile",
    "--name", "AgentRoomba",
    "--console",
    "--paths", $srcPath,
    "--collect-all", "agent_roomba",
    "--hidden-import", "agent_roomba.dashboard.server",
    "--hidden-import", "send2trash",
    "--hidden-import", "send2trash.win",
    "--hidden-import", "send2trash.win.modern",
    "--hidden-import", "send2trash.win.legacy",
    "--distpath", $dist,
    "--workpath", $work,
    "--specpath", (Join-Path $Root "build"),
    $launcher
)

python -m PyInstaller @pyiArgs
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }

$exe = Join-Path $dist "AgentRoomba.exe"
if (-not (Test-Path $exe)) { throw "Missing $exe" }

$size = (Get-Item $exe).Length
Write-Host ""
Write-Host "OK: $exe ($([math]::Round($size/1MB,1)) MB)" -ForegroundColor Green
Write-Host "Copy AgentRoomba.exe anywhere and double-click — opens the dashboard." -ForegroundColor Green

$runBat = Join-Path $dist "Start Agent Roomba.bat"
@"
@echo off
cd /d "%~dp0"
start "" "%~dp0AgentRoomba.exe"
"@ | Set-Content -Path $runBat -Encoding ASCII

Write-Host "Also: $runBat"
exit 0
