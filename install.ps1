# Copies the skill to the personal Claude Code skills folder.
param([string]$SkillsDir = (Join-Path $env:USERPROFILE '.claude\skills'))
$ErrorActionPreference = 'Stop'
$to = Join-Path $SkillsDir 'claude-tabs'
New-Item -ItemType Directory -Force (Join-Path $to 'scripts') | Out-Null
Copy-Item (Join-Path $PSScriptRoot 'claude-tabs\SKILL.md') $to -Force
Copy-Item (Join-Path $PSScriptRoot 'claude-tabs\scripts\*') (Join-Path $to 'scripts') -Force
Write-Host "Installed to $to"
