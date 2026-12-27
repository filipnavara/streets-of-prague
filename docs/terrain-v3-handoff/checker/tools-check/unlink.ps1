param([string]$X)
$X=(Resolve-Path $X).Path
foreach($t in 'H','N','C','R'){ foreach($d in "public","pipeline/.cache","pipeline/.cache/terrain3","pipeline/.cache/terrain3/verdict"){
  Get-ChildItem -LiteralPath (Join-Path $X "$t/$d") -Force | Where-Object { $_.Attributes -band [IO.FileAttributes]::ReparsePoint } | ForEach-Object { [IO.Directory]::Delete($_.FullName) } } }
"left: " + (Get-ChildItem $X -Recurse -Force -Attributes ReparsePoint | Measure-Object).Count
