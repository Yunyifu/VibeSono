<#
Install the VibeSono skill on Windows for Claude Code, Codex, WorkBuddy, CodeBuddy or any Agent Skills host.

  .\install.ps1                                  auto-detect agents, install for each (user scope)
  .\install.ps1 -Agent claude,codex
  .\install.ps1 -Agent all -Project C:\work\my-video
  .\install.ps1 -Dest D:\tools\skills            any host that reads <dir>\<skill>\SKILL.md
  .\install.ps1 -Link                            directory junction instead of a copy (development)
  .\install.ps1 -Uninstall
  .\install.ps1 -Deps                            also prepare Python deps (runs `vibesono doctor`)
#>
param(
  [string[]]$Agent = @(),
  [string]$Project = "",
  [string[]]$Dest = @(),
  [switch]$Link,
  [switch]$Uninstall,
  [switch]$Deps
)
$ErrorActionPreference = "Stop"
$Name = "vibesono"
$Src = Join-Path $PSScriptRoot "skills\$Name"
if (-not (Test-Path (Join-Path $Src "SKILL.md"))) { throw "SKILL.md not found under $Src" }

function UserDir($a) {
  switch ($a) {
    "claude"    { return Join-Path $HOME ".claude\skills" }
    "codex"     { return Join-Path $HOME ".agents\skills" }
    "agents"    { return Join-Path $HOME ".agents\skills" }
    "workbuddy" { return Join-Path $env:APPDATA "WorkBuddy\skills" }
    "codebuddy" { return Join-Path $HOME ".codebuddy\skills" }
    default     { throw "unknown agent: $a (claude, codex, workbuddy, codebuddy, agents, all)" }
  }
}
function ProjectDir($a, $p) {
  switch ($a) {
    "claude"    { return Join-Path $p ".claude\skills" }
    "codex"     { return Join-Path $p ".agents\skills" }
    "agents"    { return Join-Path $p ".agents\skills" }
    "codebuddy" { return Join-Path $p ".codebuddy\skills" }
    "workbuddy" { Write-Host "note: WorkBuddy loads user-level skills; skipping it for -Project"; return $null }
    default     { throw "unknown agent: $a" }
  }
}
function IsOurs($path) {
  $item = Get-Item $path -Force
  if ($item.LinkType) { return $true }
  $skill = Join-Path $path "SKILL.md"
  return (Test-Path $skill) -and (Select-String -Path $skill -Pattern "^name: $Name$" -Quiet)
}

$agents = @()
foreach ($a in $Agent) { foreach ($x in ($a -split ",")) { if ($x) { $agents += $x.Trim() } } }
if ($agents.Count -eq 0 -and $Dest.Count -eq 0) {
  if (Test-Path (Join-Path $HOME ".claude")) { $agents += "claude" }
  if (Test-Path (Join-Path $HOME ".codex")) { $agents += "codex" }
  if (Test-Path (Join-Path $env:APPDATA "WorkBuddy")) { $agents += "workbuddy" }
  if (Test-Path (Join-Path $HOME ".workbuddy")) { $agents += "workbuddy" }
  if (Test-Path (Join-Path $HOME ".codebuddy")) { $agents += "codebuddy" }
  if ($agents.Count -eq 0) { throw "No agent folders found. Use -Agent or -Dest." }
  Write-Host "Detected: $($agents -join ', ')"
}
if ($agents -contains "all") { $agents = @("claude", "codex", "workbuddy", "codebuddy") }

$targets = @()
foreach ($a in ($agents | Select-Object -Unique)) {
  if ($Project) { $d = ProjectDir $a (Resolve-Path $Project).Path } else { $d = UserDir $a }
  if ($d) { $targets += $d }
}
$targets += $Dest
$last = $null
foreach ($dir in ($targets | Select-Object -Unique)) {
  $dst = Join-Path $dir $Name
  if (Test-Path $dst) {
    if (-not (IsOurs $dst)) { throw "refusing to touch $dst (not a VibeSono install)" }
    Write-Host "remove $dst"
    $item = Get-Item $dst -Force
    if ($item.LinkType) { $item.Delete() } else { Remove-Item $dst -Recurse -Force }
  }
  if ($Uninstall) { continue }
  New-Item -ItemType Directory -Force -Path $dir | Out-Null
  if ($Link) {
    Write-Host "junction $dst -> $Src"
    New-Item -ItemType Junction -Path $dst -Target $Src | Out-Null
  } else {
    Write-Host "copy $Src -> $dst"
    Copy-Item $Src $dst -Recurse
    Get-ChildItem $dst -Recurse -Directory -Filter "__pycache__" | Remove-Item -Recurse -Force
  }
  $last = $dst
}
if ($Deps -and $last -and -not $Uninstall) {
  if (Get-Command py -ErrorAction SilentlyContinue) { $py = "py" } else { $py = "python" }
  & $py (Join-Path $last "scripts\vibesono.py") doctor
}
if (-not $Uninstall) { Write-Host "Done. Restart your agent if the skill does not appear." }
