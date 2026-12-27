param([string]$T)
$W='B:\streets-of-prague\.claude\worktrees\terrain-v3-street-faults-a1af8c'; $M='B:\streets-of-prague'
function L($p,$t){ if(-not (Test-Path -LiteralPath $p)){ New-Item -ItemType Junction -Path $p -Target $t | Out-Null } }
foreach($d in 'dtm','ipr_lidar','osm'){ L "$T\pipeline\.cache\$d" "$M\pipeline\.cache\$d" }
foreach($d in 'store','spikes'){ L "$T\pipeline\.cache\terrain3\$d" "$W\pipeline\.cache\terrain3\$d" }
Get-ChildItem "$W\pipeline\.cache\terrain3\verdict" -Directory | % { L "$T\pipeline\.cache\terrain3\verdict\$($_.Name)" $_.FullName }
L "$T\public\data" "$M\public\data"
