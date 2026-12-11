# DUP Agent Roomba — one-click Windows install
# Usage: right-click → Run with PowerShell  OR  double-click install.bat
[CmdletBinding()]
param(
    [switch]$NoShortcut,
    [switch]$SkipPip
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
if (-not (Test-Path (Join-Path $Root "pyproject.toml"))) {
    $Root = Split-Path -Parent $MyInvocation.MyCommand.Path
    if (-not (Test-Path (Join-Path $Root "pyproject.toml"))) {
        throw "Cannot find project root (pyproject.toml)."
    }
}

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host " Agent Roomba — Windows install" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "Folder: $Root"

function Find-Python {
    $candidates = @()
    # Prefer real installs over WindowsApps stub
    $prefer = @(
        "$env:LocalAppData\Programs\Python\Python313\python.exe",
        "$env:LocalAppData\Programs\Python\Python312\python.exe",
        "$env:LocalAppData\Programs\Python\Python311\python.exe",
        "$env:ProgramFiles\Python313\python.exe",
        "$env:ProgramFiles\Python312\python.exe"
    )
    foreach ($p in $prefer) {
        if (Test-Path $p) { $candidates += $p }
    }
    foreach ($name in @("python", "python3", "py")) {
        $cmd = Get-Command $name -ErrorAction SilentlyContinue
        if ($cmd -and $cmd.Source -notmatch "WindowsApps") {
            $candidates += $cmd.Source
        } elseif ($cmd) {
            $candidates += $cmd.Source
        }
    }
    foreach ($c in $candidates) {
        try {
            if ($c -like "*\py.exe" -or $c -like "*/py.exe" -or (Split-Path -Leaf $c) -eq "py.exe") {
                $ver = & $c -3 -c "import sys; print('%d.%d'%sys.version_info[:2]); print(sys.executable)" 2>$null
                if ($LASTEXITCODE -eq 0 -and $ver) {
                    $lines = @($ver | ForEach-Object { "$_".Trim() } | Where-Object { $_ })
                    $real = if ($lines.Count -ge 2) { $lines[1] } else { $c }
                    return @{ Exe = $real; Pref = @(); Ver = $lines[0]; Launcher = $c }
                }
            } else {
                $ver = & $c -c "import sys; print('%d.%d'%sys.version_info[:2]); print(sys.executable)" 2>$null
                if ($LASTEXITCODE -eq 0 -and $ver) {
                    $lines = @($ver | ForEach-Object { "$_".Trim() } | Where-Object { $_ })
                    $real = if ($lines.Count -ge 2) { $lines[1] } else { $c }
                    return @{ Exe = $real; Pref = @(); Ver = $lines[0]; Launcher = $c }
                }
            }
        } catch { }
    }
    return $null
}

$py = Find-Python
if (-not $py) {
    Write-Host ""
    Write-Host "Python 3.11+ not found." -ForegroundColor Red
    Write-Host "Install from https://www.python.org/downloads/  (tick 'Add python.exe to PATH')" -ForegroundColor Yellow
    Write-Host "Or use the standalone AgentRoomba.exe from dist/ after build_exe.ps1" -ForegroundColor Yellow
    exit 2
}

$major, $minor = $py.Ver.Split(".") | ForEach-Object { [int]$_ }
if ($major -lt 3 -or ($major -eq 3 -and $minor -lt 11)) {
    Write-Host "Need Python >= 3.11 (found $($py.Ver))" -ForegroundColor Red
    exit 2
}

Write-Host "Python: $($py.Exe) $($py.Ver)"

if (-not $SkipPip) {
    Write-Host "Installing package (editable)…"
    & $py.Exe -m pip install --upgrade pip
    & $py.Exe -m pip install -e "$Root"
    if ($LASTEXITCODE -ne 0) { throw "pip install failed" }
}

# Resolve agent-roomba.exe from that interpreter's Scripts (full path — PATH not required)
$scripts = (& $py.Exe -c "import sysconfig; print(sysconfig.get_path('scripts'))").Trim()
$roombaExe = Join-Path $scripts "agent-roomba.exe"
$uiExe = Join-Path $scripts "agent-roomba-ui.exe"
if (Test-Path $uiExe) {
    $startCmd = "`"$uiExe`""
} elseif (Test-Path $roombaExe) {
    $startCmd = "`"$roombaExe`" dashboard"
} else {
    $startCmd = "`"$($py.Exe)`" -m agent_roomba.launcher"
}
Write-Host "Launch: $startCmd"

# Desktop + Start Menu launchers (.bat — no admin needed)
$desktop = [Environment]::GetFolderPath("Desktop")
$startMenu = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\DUP Labs"
New-Item -ItemType Directory -Force -Path $startMenu | Out-Null

$batBody = @"
@echo off
title Agent Roomba
cd /d "$Root"
$startCmd
"@

$desktopBat = Join-Path $desktop "Agent Roomba.bat"
$menuBat = Join-Path $startMenu "Agent Roomba.bat"
if (-not $NoShortcut) {
    # UTF-8 with BOM so RU usernames in paths survive cmd.exe
    $utf8Bom = New-Object System.Text.UTF8Encoding $true
    [System.IO.File]::WriteAllText($desktopBat, $batBody, $utf8Bom)
    [System.IO.File]::WriteAllText($menuBat, $batBody, $utf8Bom)
    Write-Host "Shortcut: $desktopBat" -ForegroundColor Green
    Write-Host "Start Menu: $menuBat" -ForegroundColor Green
}

# Verify
& $py.Exe @($py.Pref) -c "import agent_roomba; print('version', agent_roomba.__version__)"
Write-Host ""
Write-Host "DONE. Double-click 'Agent Roomba' on the Desktop." -ForegroundColor Green
Write-Host "Or run: agent-roomba dashboard" -ForegroundColor Green
Write-Host "UI: http://127.0.0.1:8788/" -ForegroundColor Green
exit 0
