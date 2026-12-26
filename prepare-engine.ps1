$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$BuildRoot = Join-Path $RepoRoot "build"
$EngineRoot = Join-Path $RepoRoot "engine"
$Commit = "88eb5d4a216c6d68ca3acd23a331038b52d3b889"
$Archive = Join-Path $BuildRoot "flowseal-source.zip"
$Extract = Join-Path $BuildRoot "flowseal-source"

New-Item -ItemType Directory -Force -Path $BuildRoot | Out-Null
if (Test-Path $EngineRoot) { Remove-Item -Recurse -Force $EngineRoot }
if (Test-Path $Extract) { Remove-Item -Recurse -Force $Extract }

$Url = "https://github.com/Flowseal/zapret-discord-youtube/archive/$Commit.zip"
Write-Host "Downloading pinned Flowseal source: $Commit"
Invoke-WebRequest -Uri $Url -OutFile $Archive
Expand-Archive -LiteralPath $Archive -DestinationPath $Extract -Force

$Source = Get-ChildItem -LiteralPath $Extract -Directory | Select-Object -First 1
if (-not $Source) { throw "Flowseal source archive did not contain a directory." }

New-Item -ItemType Directory -Force -Path $EngineRoot | Out-Null
$Items = @("bin", "lua", "lists", "utils", ".service", "service.bat", "LICENSE.txt", "README.md")
foreach ($Item in $Items) {
    $From = Join-Path $Source.FullName $Item
    if (-not (Test-Path $From)) { throw "Required upstream item is missing: $Item" }
    Copy-Item -LiteralPath $From -Destination $EngineRoot -Recurse -Force
}

Get-ChildItem -LiteralPath $Source.FullName -Filter "general*.bat" -File | ForEach-Object {
    $Content = [System.IO.File]::ReadAllText($_.FullName)
    # Keep upstream strategies, but skip service preflight commands that change
    # global TCP timestamp settings or start background update checks.
    $Content = [regex]::Replace($Content, '(?im)^\s*call\s+service\.bat\s+status_zapret\s*\r?\n', '')
    $Content = [regex]::Replace($Content, '(?im)^\s*call\s+service\.bat\s+check_updates\s*\r?\n', '')
    $Target = Join-Path $EngineRoot $_.Name
    [System.IO.File]::WriteAllText($Target, $Content, [System.Text.UTF8Encoding]::new($false))
}

if (-not (Test-Path (Join-Path $EngineRoot "bin\winws2.exe"))) { throw "winws2.exe missing from upstream bundle." }
if (-not (Test-Path (Join-Path $EngineRoot "bin\WinDivert64.sys"))) { throw "WinDivert64.sys missing from upstream bundle." }
if (-not (Get-ChildItem -LiteralPath $EngineRoot -Filter "general*.bat" -File)) { throw "No strategy scripts were copied." }

Write-Host "Engine prepared at $EngineRoot"
