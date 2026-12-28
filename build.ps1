# Build dist\MtgChecklist.exe (single file, windowed, with bundled web UI + data + icons).
# Usage:  .\build.ps1
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

$py = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path $py)) { $py = 'python' }

& $py -m PyInstaller `
  --noconfirm `
  --clean `
  --onefile `
  --windowed `
  --name MtgChecklist `
  --icon "$root\app\assets\app.ico" `
  --version-file "$root\tools\version_info.txt" `
  --add-data "$root\web;web" `
  --add-data "$root\data;data" `
  --add-data "$root\app\assets;app\assets" `
  --paths $root `
  --exclude-module tkinter `
  --distpath 'dist' `
  --workpath 'build\pyinstaller' `
  --specpath 'build' `
  'run.py'

if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed with exit code $LASTEXITCODE" }
$exe = Join-Path $root 'dist\MtgChecklist.exe'
Get-Item $exe | Select-Object FullName, @{n = 'SizeMB'; e = { [math]::Round($_.Length / 1MB, 2) } }, LastWriteTime
