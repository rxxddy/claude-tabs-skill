param([string]$Id, [string]$Mode = 'resume')
Get-ChildItem env: | Where-Object { ($_.Name -like 'CLAUDE*' -and $_.Name -ne 'CLAUDE_CONFIG_DIR') -or $_.Name -eq 'AI_AGENT' } | ForEach-Object { Remove-Item "env:$($_.Name)" }
if ($Mode -eq 'new') { claude --session-id $Id } else { claude --resume $Id }
