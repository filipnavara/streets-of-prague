param([string]$T)
foreach($d in 'public','pipeline\.cache','pipeline\.cache\terrain3','pipeline\.cache\terrain3\verdict'){
 Get-ChildItem -LiteralPath (Join-Path $T $d) -Force | ? { $_.Attributes -band [IO.FileAttributes]::ReparsePoint } | % { [IO.Directory]::Delete($_.FullName) } }
"left: " + (Get-ChildItem $T -Recurse -Force -Attributes ReparsePoint | Measure-Object).Count
